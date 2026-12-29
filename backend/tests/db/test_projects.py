"""Kişisel projeler gerçek Postgres'te (göç 0128, KPA; security KPA §3 şart 8): `projects`'te başka kurumun satırı
görünmez ve yazılamaz (RLS + FORCE; `test_rls`'in kuralları burada: paylaşılan `TENANT_TABLES` tohumuna
yaslanılmaz), `hisar_ro` okuyamaz; sohbet yalnızca kendi kurumunun projesine ve yalnızca genel hedefle bağlanır (FK,
CHECK; projedeki yetki serviste, göç 0131); kullanıcı silinince projeleri ve sohbetleri, proje silinince sahibin
sohbetleri ve iletileri gider, başkasınınki projesiz kalır; saklama süpürücüsü projeyi silmez; göç verisiyle geri alınıp yeniden kurulur. Depo (`PgProjectRepository`) aynı testlerde."""
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import make_engine, tenant_session
from modules.conversations.adapters.pg_projects import PgProjectRepository
from modules.conversations.adapters.pg_retention import PgConversationRetention
from tests.fixtures.db import _alembic, _url, restore_head


@pytest.fixture
async def superuser_engine(migrated):
    """RLS'i atlayan rol: yalnızca test kurumu açmak ve temizlemek için (uygulama asla bununla bağlanmaz)."""
    engine = make_engine(_url(migrated, "hisar"))
    yield engine
    await engine.dispose()


@pytest.fixture
async def pair(superuser_engine):
    """Bu dosyaya ait iki taze kurum, her birinde iki kullanıcı; sonda kaskatla silinir."""
    tenants = {uuid.uuid4(): (uuid.uuid4(), uuid.uuid4()) for _ in range(2)}
    async with superuser_engine.begin() as conn:
        for t, users in tenants.items():
            await conn.execute(text("INSERT INTO tenants (id, name, slug, status) VALUES (:i, :s, :s, 'active')"),
                               {"i": t, "s": f"kpa-{t.hex[:10]}"})
            for u in users:
                await conn.execute(text("INSERT INTO users (id, tenant_id, idp_subject, email) VALUES (:u, :t, :s, :e)"),
                                   {"u": u, "t": t, "s": f"kc-{u.hex[:10]}", "e": f"{u.hex[:10]}@kpa.test"})
    yield list(tenants.items())
    async with superuser_engine.begin() as conn:
        await conn.execute(text("DELETE FROM tenants WHERE id = ANY(:i)"), {"i": list(tenants)})


async def _conversation(s, tenant, user, project=None, kind="general", assistant=None) -> uuid.UUID:
    return (await s.execute(text("""
        INSERT INTO conversations (tenant_id, user_id, target_kind, assistant_id, title, project_id)
        VALUES (:t, :u, :k, :a, 'Başlık', :p) RETURNING id"""),
        {"t": tenant, "u": user, "k": kind, "a": assistant, "p": project})).scalar_one()


async def test_rls_hides_and_rejects_other_tenants_rows(app_engine, app_sessions, pair):
    (a, (ua, _)), (b, (ub, _)) = pair
    for t, u in ((a, ua), (b, ub)):
        async with tenant_session(app_sessions, t) as s:
            await PgProjectRepository(s, t).create(u, "Proje", "Talimat")
    async with app_engine.connect() as conn:                                       # bağlamsız: sıfır satır
        assert (await conn.execute(text("SELECT count(*) FROM projects"))).scalar() == 0
    async with tenant_session(app_sessions, a) as s:                               # yalnızca kendi satırı
        seen = set((await s.execute(text("SELECT DISTINCT tenant_id FROM projects WHERE tenant_id = ANY(:i)"),
                                    {"i": [a, b]})).scalars())
        assert seen == {a}
        changed = await s.execute(text("UPDATE projects SET name = 'x' WHERE tenant_id = :b"), {"b": b})
        assert changed.rowcount == 0
    with pytest.raises(DBAPIError, match="row-level security"):                    # başkası adına yazılamaz
        async with tenant_session(app_sessions, a) as s:
            await s.execute(text("INSERT INTO projects (tenant_id, user_id, name) VALUES (:b, :u, 'x')"),
                            {"b": b, "u": ub})


async def test_table_is_forced_and_hidden_from_read_only_role(owner_engine, ro_engine):
    async with owner_engine.connect() as conn:
        row = (await conn.execute(text("""
            SELECT relrowsecurity AND relforcerowsecurity,
                   (SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid AND p.polqual IS NOT NULL
                                                       AND p.polwithcheck IS NOT NULL)
              FROM pg_class c WHERE relname = 'projects'"""))).one()
    assert tuple(row) == (True, 1)
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ro_engine.connect() as conn:
            await conn.execute(text("SELECT 1 FROM projects"))


async def test_repository_scope_and_conversation_binding(app_sessions, superuser_engine, pair):
    (t, (owner, other)), (b, (stranger, _)) = pair
    async with tenant_session(app_sessions, t) as s:
        repo = PgProjectRepository(s, t)
        project = await repo.create(owner, "Bütçe", "Madde madde yaz")
        assert (await repo.find(project.id, other)).owner_id == owner       # yetki kararı serviste
        assert await repo.list(other) == [] and await repo.delete(other, project.id) is None
        assert await repo.update(project.id, owner, "x", "", version=project.version + 1, by_other=False) is None
        cid = await _conversation(s, t, owner, project.id)
        await _conversation(s, t, other, project.id)          # başka kullanıcının projesindeki sohbet bağlanır
        for user in (owner, other):                           # sayaç isteyenin kendi sohbetleri
            assert (await repo.find(project.id, user)).conversation_count == 1
        assert await repo.conversation_ids(owner, project.id) == [cid]
        assert await repo.others_conversation_count(owner, project.id) == 1
        updated = await repo.update(project.id, owner, "Bütçe 2", "Kısa yaz", version=project.version, by_other=False)
        assert (updated.name, updated.version) == ("Bütçe 2", project.version + 1)
        assert await repo.count(owner) == 1
    async with tenant_session(app_sessions, b) as s:          # başka kurumdan görünmez, yazılmaz
        repo = PgProjectRepository(s, b)
        assert await repo.find(project.id, stranger) is None and not await repo.lock(project.id)
        assert await repo.update(project.id, stranger, "x", "", version=updated.version, by_other=False) is None
    with pytest.raises(IntegrityError):                       # başka kurumun projesine bağlanan sohbet
        async with tenant_session(app_sessions, b) as s:
            await _conversation(s, b, stranger, project.id)
    async with superuser_engine.begin() as conn:              # asistan hedefli sohbete proje verilemez (CHECK)
        assistant = (await conn.execute(text(
            "INSERT INTO assistants (tenant_id, slug, name, definition) VALUES (:t, 'kpa-asistan', 'A', '{}') "
            "RETURNING id"), {"t": t})).scalar_one()
    with pytest.raises(IntegrityError, match="conversations_project_general"):
        async with tenant_session(app_sessions, t) as s:
            await _conversation(s, t, owner, project.id, kind="assistant", assistant=assistant)
    for name, instructions in (("", ""), ("x" * 81, ""), ("Ad", "x" * 20_001)):           # saklama CHECK'i
        with pytest.raises(IntegrityError):
            async with tenant_session(app_sessions, t) as s:
                await PgProjectRepository(s, t).create(owner, name, instructions)


async def test_deletes_cascade_and_retention_keeps_project(app_sessions, superuser_engine, pair):
    (t, (owner, other)), _ = pair
    async with tenant_session(app_sessions, t) as s:
        repo = PgProjectRepository(s, t)
        gone, kept = await repo.create(owner, "Silinecek", ""), await repo.create(other, "Kalan", "")
        cid = await _conversation(s, t, owner, gone.id)
        await s.execute(text("INSERT INTO conversation_messages (tenant_id, conversation_id, seq, role, content) "
                             "VALUES (:t, :c, 0, 'user', 'Soru')"), {"t": t, "c": cid})
        theirs = await _conversation(s, t, other, gone.id)
        await s.execute(text("INSERT INTO conversation_messages (tenant_id, conversation_id, seq, role, content) "
                             "VALUES (:t, :c, 0, 'user', 'Soru')"), {"t": t, "c": theirs})
        old = await _conversation(s, t, other, kept.id)
        await s.execute(text("UPDATE conversations SET updated_at = now() - interval '100 days' WHERE id = :c"),
                        {"c": old})
    async with tenant_session(app_sessions, t) as s:          # proje silinince sahibin sohbeti ve iletileri
        assert await PgProjectRepository(s, t).delete(owner, gone.id) == [cid]
        assert (await s.execute(text("SELECT count(*) FROM conversations WHERE id = :c"), {"c": cid})).scalar() == 0
        assert (await s.execute(text("SELECT count(*) FROM conversation_messages WHERE conversation_id = :c"),
                                {"c": cid})).scalar() == 0
        left = (await s.execute(text("""
            SELECT c.project_id, count(m.*) FROM conversations c
              JOIN conversation_messages m ON (m.tenant_id, m.conversation_id) = (c.tenant_id, c.id)
             WHERE c.id = :c GROUP BY c.id, c.project_id"""), {"c": theirs})).one()
        assert tuple(left) == (None, 1)                       # başkasının sohbeti iletileriyle, projesiz
    async with tenant_session(app_sessions, t) as s:          # saklama süpürücüsü sohbeti siler, projeyi değil
        assert await PgConversationRetention(s, t, None).purge_conversations(timedelta(days=90)) == 1  # type: ignore[arg-type]
        assert (await PgProjectRepository(s, t).find(kept.id, other)).conversation_count == 0
    async with tenant_session(app_sessions, t) as s:
        await _conversation(s, t, other, kept.id)
        mine = await _conversation(s, t, owner, kept.id)
    async with superuser_engine.begin() as conn:              # kullanıcı silinince projeleri ve sohbetleri
        await conn.execute(text("DELETE FROM users WHERE id = :u"), {"u": other})
        left = (await conn.execute(text("SELECT (SELECT count(*) FROM projects WHERE user_id = :u), "
                                        "(SELECT count(*) FROM conversations WHERE user_id = :u)"),
                                   {"u": other})).one()
        assert (await conn.execute(text("SELECT project_id FROM conversations WHERE id = :c"),
                                   {"c": mine})).scalar_one() is None      # sahibi silinen projedeki başka sohbet kalır
    assert tuple(left) == (0, 0)


async def test_migration_round_trips_with_data(migrated, superuser_engine, app_sessions, pair, tenants):
    """Geri almada proje sohbetleri proje dışı genel sohbet olarak kalır; yeniden kurulumda tablo ve bağ boş gelir.
    Tur paylaşılan `projects` tohumunu düşürür: sonda `restore_head` geri koyar (`test_rls`)."""
    (t, (owner, _)), _ = pair
    async with tenant_session(app_sessions, t) as s:
        project = await PgProjectRepository(s, t).create(owner, "Proje", "Talimat")
        cid = await _conversation(s, t, owner, project.id)
    try:
        _alembic(migrated, "downgrade", "0127")
        async with superuser_engine.connect() as conn:
            assert (await conn.execute(text("SELECT to_regclass('projects')"))).scalar() is None
            assert (await conn.execute(text("SELECT target_kind FROM conversations WHERE id = :c"),
                                       {"c": cid})).scalar() == "general"
    finally:
        await restore_head(migrated, async_sessionmaker(superuser_engine), tenants)
    async with tenant_session(app_sessions, t) as s:
        assert await PgProjectRepository(s, t).list(owner) == []
        assert (await s.execute(text("SELECT project_id FROM conversations WHERE id = :c"), {"c": cid})).scalar() \
            is None
