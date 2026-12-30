"""Koşu ayrıntısı tablosu (KAY, göç 0141 `run_details`): kiracı izolasyonu, kapalı roller, UPDATE yok, koşuyla silinme,
göçün geri alınması. Gerçek Postgres; uygulama rolü."""
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.harness.adapters.pg_run_log import PgRunLog
from modules.harness.domain.run_record import RunRecord
from tests.fixtures.db import _alembic, restore_head

INSERT = text("INSERT INTO run_details (tenant_id, run_id, steps) VALUES (:t, :r, '[]')")


async def new_run(sessions, tenant, **over) -> uuid.UUID:
    return await PgRunLog(sessions).record(tenant, RunRecord(
        "ayrinti-db", over.pop("channel", "portal"), over.pop("started", datetime.now(UTC)), 100, "answered",
        **{"detail_on": True, **over}))


async def stored(sessions, tenant) -> set[uuid.UUID]:
    async with tenant_session(sessions, tenant) as s:
        return set((await s.execute(text("SELECT run_id FROM run_details"))).scalars())


@pytest.fixture
async def sessions(app_engine, tenants):
    made = async_sessionmaker(app_engine, expire_on_commit=False)
    yield made
    for t in ("acme", "globex"):
        async with tenant_session(made, tenants[t]["tenant"]) as s:
            await s.execute(text("DELETE FROM runs WHERE assistant_slug = 'ayrinti-db'"))


async def test_details_are_isolated_and_vanish_with_the_run(sessions, app_engine, owner_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    ours, theirs = await new_run(sessions, acme), await new_run(sessions, globex)
    for tenant, run in ((acme, ours), (globex, theirs)):
        async with tenant_session(sessions, tenant) as s:
            await s.execute(INSERT, {"t": tenant, "r": run})
    assert ours in await stored(sessions, acme) and theirs not in await stored(sessions, acme)
    async with app_engine.connect() as conn:                                  # bağlamsız: sıfır satır
        assert (await conn.execute(text("SELECT count(*) FROM run_details"))).scalar() == 0
    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_session(sessions, acme) as s:
            await s.execute(INSERT, {"t": globex, "r": theirs})
    with pytest.raises(IntegrityError):                                       # başka kurumun koşusuna bağlanamaz
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("DELETE FROM run_details"))
            await s.execute(INSERT, {"t": acme, "r": uuid.uuid4()})
    async with owner_engine.connect() as conn:
        row = (await conn.execute(text(
            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = 'run_details'"))).one()
    assert row.relrowsecurity and row.relforcerowsecurity
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("DELETE FROM runs WHERE id = :r"), {"r": ours})
    assert ours not in await stored(sessions, acme) and theirs in await stored(sessions, globex)


async def test_table_grants(owner_engine, tenants):
    async with owner_engine.connect() as conn:
        allowed = {(role, right) for role in ("hisar_app", "hisar_ro", "hisar_ops")
                   for right in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE")
                   if (await conn.execute(text("SELECT has_table_privilege(:r, 'run_details', :p)"),
                                          {"r": role, "p": right})).scalar()}
        assert allowed == {("hisar_app", right) for right in ("SELECT", "INSERT", "DELETE")}
        for role in ("hisar_ro", "hisar_ops"):
            assert not (await conn.execute(text("SELECT has_any_column_privilege(:r, 'run_details', 'SELECT')"),
                                           {"r": role})).scalar()
        assert not (await conn.execute(text("SELECT has_column_privilege('hisar_ro', 'runs', 'detail_on', 'SELECT')")
                                       )).scalar()


async def test_migration_can_be_undone(migrated, owner_engine, tenants):
    sessions = async_sessionmaker(owner_engine)
    try:
        _alembic(migrated, "downgrade", "0140")
        async with owner_engine.connect() as conn:
            assert (await conn.execute(text("SELECT to_regclass('run_details')"))).scalar() is None
            assert (await conn.execute(text("SELECT count(*) FROM information_schema.columns WHERE table_name = 'runs' "
                                            "AND column_name = 'detail_on'"))).scalar() == 0
    finally:
        await restore_head(migrated, sessions, tenants)
