"""Görev belleği (göç 0068, ADR-076): resmî `AsyncPostgresStore`, kiracı ayrımı üstünde, gerçek Postgres'te — yaz, oku,
ara, sil; RLS kurumları ayırır; hisar_ro okuyamaz; göç paketin şemasıyla aynı."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from modules.harness.adapters.checkpointer import TenantCheckpointers, conninfo


@pytest.fixture
async def pools(urls):
    p = TenantCheckpointers(conninfo(urls["app"]))
    yield p
    await p.close()


async def test_put_get_search_delete_and_tenant_isolation(pools, tenants, app_engine):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    ns = ("task", str(uuid.uuid4()))
    store = await pools.store(acme)
    await store.aput(ns, "kart-1", {"not": "SCRUM-1 kapatıldı"})
    await store.aput(ns, "kart-2", {"not": "SCRUM-2 kapatıldı"})
    assert (await store.aget(ns, "kart-1")).value == {"not": "SCRUM-1 kapatıldı"}
    assert {i.key for i in await store.asearch(ns, limit=10)} == {"kart-1", "kart-2"}
    other = await pools.store(globex)
    assert await other.aget(ns, "kart-1") is None and await other.asearch(ns, limit=10) == []    # RLS
    await other.aput(ns, "kart-3", {"not": "başka kurum"})        # aynı ad alanı başka kurumda: ayrı satır değil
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


@pytest.mark.parametrize("table", ["store", "store_migrations", "task_level_changes", "task_settings"])
async def test_closed_to_debug_role(ro_engine, table):
    async with ro_engine.connect() as conn:
        with pytest.raises(DBAPIError, match="permission denied"):
            await conn.execute(text(f"SELECT 1 FROM {table} LIMIT 1"))
