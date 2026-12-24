"""Görev belleği (göç 0068, ADR-076): resmî `AsyncPostgresStore`, kiracı ayrımı üstünde, gerçek Postgres'te — yaz, oku,
ara, sil; RLS kurumları ayırır; hisar_ro okuyamaz; göç paketin şemasıyla aynı."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from modules.harness.adapters.tenant_checkpointers import TenantCheckpointers, conninfo


def _engine(urls):
    from sqlalchemy.ext.asyncio import create_async_engine
    return create_async_engine(urls["app"])


@pytest.fixture
async def pools(urls):
    p = TenantCheckpointers(conninfo(urls["app"]), embedding_dims=1024)
    yield p
    await p.close()


async def test_put_get_search_delete_and_tenant_isolation(pools, tenants, app_engine):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    ns = ("task", str(uuid.uuid4()))
    store = await pools.store(acme)
    await store.aput(ns, "kart-1", {"note": "SCRUM-1 kapatıldı"})
    await store.aput(ns, "kart-2", {"note": "SCRUM-2 kapatıldı"})
    assert (await store.aget(ns, "kart-1")).value == {"note": "SCRUM-1 kapatıldı"}
    assert {i.key for i in await store.asearch(ns, limit=10)} == {"kart-1", "kart-2"}
    other = await pools.store(globex)
    assert await other.aget(ns, "kart-1") is None and await other.asearch(ns, limit=10) == []    # RLS
    await other.aput(ns, "kart-3", {"note": "başka kurum"})        # aynı ad alanı başka kurumda: ayrı satır değil
    assert {i.key for i in await store.asearch(ns, limit=10)} == {"kart-1", "kart-2"}
    await store.adelete(ns, "kart-1")
    assert await store.aget(ns, "kart-1") is None
    async with app_engine.connect() as conn:                       # kiracı bağlamı yok: hiçbir satır
        assert (await conn.execute(text("SELECT count(*) FROM store"))).scalar_one() == 0


def test_migration_matches_package_schema():
    """Paket yükseltilip store şeması değişirse kırılır: göç 0068 paketin MIGRATIONS listesiyle aynı kalmalı."""
    import importlib
    import re
    from pathlib import Path

    from langgraph.store.postgres.base import MIGRATIONS
    migration = importlib.import_module("migrations.versions.0068_task_full_autonomy")
    assert len(MIGRATIONS) - 1 == migration.STORE_MIGRATION_VERSION
    source = re.sub(r"\s+", " ", Path(migration.__file__).read_text())
    for column in ("prefix text NOT NULL", "key text NOT NULL", "value jsonb NOT NULL", "expires_at TIMESTAMP WITH TIME "
                   "ZONE", "ttl_minutes INT", "PRIMARY KEY (prefix, key)"):
        assert column in source, column
    for column in re.findall(r"^\s*(\w+ [a-zA-Z]+[^,\n]*)", MIGRATIONS[0].split("(", 1)[1], re.M):
        name = column.split()[0]
        assert name in source, name


@pytest.mark.parametrize("table", ["store", "store_vectors", "store_migrations", "task_level_changes", "task_settings"])
async def test_closed_to_debug_role(ro_engine, table):
    async with ro_engine.connect() as conn:
        with pytest.raises(DBAPIError, match="permission denied"):
            await conn.execute(text(f"SELECT 1 FROM {table} LIMIT 1"))


async def test_semantic_index_keeps_tenants_apart(pools, tenants):
    """AM5: anlamsal arama gerçek pgvector şemasında çalışır; RLS vektör tablosunda da kurumları ayırır."""
    async def embed(texts):
        return [[1.0 if "vpn" in t.lower() else 0.0, 0.5, *[0.0] * 1022] for t in texts]
    index = {"dims": 1024, "embed": embed, "fields": ["note"], "distance_type": "cosine"}
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    ns = ("user", str(acme), uuid.uuid4().hex)
    store = await pools.store(acme, index)
    await store.aput(ns, "a", {"note": "VPN kapatılamaz"})
    await store.aput(ns, "b", {"note": "Raporlar kısa olsun"})
    found = await store.asearch(ns, query="vpn", limit=2)
    assert [i.key for i in found] == ["a", "b"] and found[0].score > found[1].score
    other = await pools.store(globex, index)
    assert await other.asearch(ns, query="vpn", limit=2) == []
    await store.aput(ns, "c", {"note": "VPN eski"}, ttl=-1)              # süresi dolan görünmez
    assert "c" not in [i.key for i in await store.asearch(ns, query="vpn", limit=5)]
    await store.adelete(ns, "a")
    assert [i.key for i in await store.asearch(ns, query="vpn", limit=2)] == ["b"]


async def test_portal_lists_and_forgets_task_memory(pools, tenants, app_engine):
    """Portal görevin belleğini SQL'den okur (paketin `task.<görev>` ad alanı biçimi) ve siler."""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from hisar_core.db import tenant_session
    from modules.harness.adapters.pg_tasks import PgTaskRepository
    acme = tenants["acme"]["tenant"]
    task = uuid.uuid4()
    store = await pools.store(acme)
    await store.aput(("task", str(task)), "SCRUM-1", {"note": "kapatıldı"})
    await store.aput(("task", str(uuid.uuid4())), "başka", {"note": "başka görev"})
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        repo = PgTaskRepository(s, acme)
        assert [(k, n) for k, n, _ in await repo.memory(task)] == [("SCRUM-1", "kapatıldı")]
        assert await repo.forget(task, "SCRUM-1") == 1 and await repo.memory(task) == []


async def test_portal_memory_lists_edits_forgets_and_keeps_people_apart(pools, tenants, urls):
    """AM5: portal görünümü paketin ad alanı biçimiyle; düzeltilen not yeniden dizinlenir; başka kullanıcı görmez;
    üye silinince kişisel bellek ve ayar gider."""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from hisar_core.db import tenant_session
    from modules.harness.adapters.pg_memory import PgMemoryRepository
    from modules.harness.ports import MemoryPreferences
    from modules.harness.services.long_memory import (
        LongMemory,
        memory_index,
        settings_namespace,
        user_namespace,
        user_prefix,
    )

    async def embed(text_):
        return [1.0, *[0.0] * 1023]
    acme = tenants["acme"]["tenant"]
    store = await pools.store(acme, memory_index(embed))
    ayse, mehmet = f"u-{uuid.uuid4().hex}", f"u-{uuid.uuid4().hex}"
    memory = LongMemory(store, acme, ayse, "a", True, False, False, 10, 500, 5, 0.1, 60.0)
    assert await memory.remember_user({"note": "Rapor kısa olsun"}) == "Kaydedildi."
    root, other = ".".join(user_prefix(acme, ayse)), ".".join(user_prefix(acme, mehmet))
    mine = f"{root}.{user_namespace(acme, ayse, 'a')[-1]}"
    engine = _engine(urls)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        repo = PgMemoryRepository(s, acme)
        key, note, _ = (await repo.notes(mine, 10))[0]
        assert note == "Rapor kısa olsun" and await repo.notes_under(other, 10) == []
        assert [r[2] for r in await repo.notes_under(root, 10)] == ["Rapor kısa olsun"]
        assert await repo.edit(mine, key, "Rapor çok kısa olsun") == 1
        assert await repo.edit(other, key, "başkası") == 0
    assert "Rapor çok kısa olsun" in await memory.recalled("rapor")
    assert (await store.aget(user_namespace(acme, ayse, "a"), key)).value == {"note": "Rapor çok kısa olsun", "assistant": ""}
    async with tenant_session(sessions, acme) as s:
        repo = PgMemoryRepository(s, acme)
        settings = ".".join(settings_namespace(acme, ayse))
        assert await repo.preferences(settings, "settings") == MemoryPreferences()        # kayıt yok: kapalı
        await repo.save_preferences(settings, "settings", {"off": True})
        assert await repo.preferences(settings, "settings") == MemoryPreferences(off=True)
        await repo.save_preferences(settings, "settings", {"general_chat": True})          # öbür alan korunur (GY)
        assert await repo.preferences(settings, "settings") == MemoryPreferences(off=True, general_chat=True)
        await repo.save_preferences(settings, "settings", {"off": False})
        assert await repo.preferences(settings, "settings") == MemoryPreferences(general_chat=True)
        assert await repo.forget(mine, key) == 1
    await engine.dispose()


async def test_reasoning_choice_shares_the_settings_record_and_stays_with_its_owner(app_engine, tenants):
    """GDS: düşünme seviyesi bellek ayarıyla aynı kayıtta; iki yazma birbirinin alanını korur; başka kişi ve başka
    kurum okuyamaz (RLS ve süzgeç)."""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from hisar_core.db import tenant_session
    from modules.harness.adapters.pg_memory import PgMemoryRepository, PgSavedReasoning
    from modules.harness.ports import MemoryPreferences
    from modules.harness.services.long_memory import settings_prefix

    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    ayse = f"u-{uuid.uuid4().hex}"
    mine, other = settings_prefix(acme, ayse), settings_prefix(acme, "u-baska")
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        repo = PgMemoryRepository(s, acme)
        assert await repo.reasoning_preference(mine, "settings") is None                       # kayıt yok
        await repo.save_preferences(mine, "settings", {"off": True, "general_chat": True})
        assert await repo.reasoning_preference(mine, "settings") is None                       # alan yok
        await repo.save_preferences(mine, "settings", {"reasoning_effort": "high"})
        assert await repo.preferences(mine, "settings") == MemoryPreferences(off=True, general_chat=True)
        await repo.save_preferences(mine, "settings", {"off": False})
        assert await repo.reasoning_preference(mine, "settings") == "high"
        assert await repo.reasoning_preference(other, "settings") is None                      # başka kişi
    saved = PgSavedReasoning(sessions)                     # koşu tarafının okuması (agent-service, runs-worker)
    assert (await saved(acme, mine, "settings"), await saved(globex, mine, "settings")) == ("high", None)
    async with tenant_session(sessions, globex) as s:
        for claimed in (globex, acme):                     # süzgeç; süzgeç yanlış kurumla çağrılsa da RLS
            assert await PgMemoryRepository(s, claimed).reasoning_preference(mine, "settings") is None
    async with tenant_session(sessions, acme) as s:
        repo = PgMemoryRepository(s, acme)
        await repo.save_preferences(mine, "settings", {"reasoning_effort": None})              # kurumun seçimi
        assert await repo.reasoning_preference(mine, "settings") is None
        assert await repo.forget(mine, "settings") == 1


async def test_reading_a_note_does_not_extend_its_retention(pools, tenants, app_engine):
    """AM5: saklama süresi yazmadan sayılır; okuma (hatırlama, arama) uzatmaz."""
    async def embed(texts):
        return [[1.0, *[0.0] * 1023] for _ in texts]
    acme = tenants["acme"]["tenant"]
    store = await pools.store(acme, {"dims": 1024, "embed": embed, "fields": ["note"], "distance_type": "cosine"})
    ns = ("user", str(acme), uuid.uuid4().hex)
    await store.aput(ns, "k", {"note": "Rapor kısa olsun"}, ttl=60.0)

    async def expires():
        async with app_engine.connect() as conn:
            await conn.execute(text("SELECT set_config('app.tenant_id', :t, false)"), {"t": str(acme)})
            return (await conn.execute(text("SELECT expires_at FROM store WHERE prefix = :p AND key = 'k'"),
                                       {"p": ".".join(ns)})).scalar_one()
    before = await expires()
    await store.aget(ns, "k")
    await store.asearch(ns, query="rapor", limit=1)
    assert await expires() == before
    await store.adelete(ns, "k")
