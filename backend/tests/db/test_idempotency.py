"""Idempotency deposu gerçek Postgres'te: ayırma, eşzamanlılık, kiracı izolasyonu."""
import asyncio

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.config import get_settings
from hisar_core.errors import AppError
from hisar_core.limits import load_defaults
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.studio.adapters.pg_tables import PgStudioTables

DEFAULTS = load_defaults(get_settings().limits_file)
SCOPE = "api_keys.create"


@pytest.fixture
def scope(app_engine):
    return PgTenantScope(async_sessionmaker(app_engine, expire_on_commit=False), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)


async def test_reserve_complete_replay(scope, tenants):
    acme = tenants["acme"]["tenant"]
    async with scope(acme) as uow:
        assert await uow.idempotency.reserve(SCOPE, "db-idem-0001", "h1") is None
    async with scope(acme) as uow:
        with pytest.raises(AppError) as exc:
            await uow.idempotency.reserve(SCOPE, "db-idem-0001", "h1")
        assert exc.value.code == "idempotency_in_progress"
    async with scope(acme) as uow:
        await uow.idempotency.complete(SCOPE, "db-idem-0001", {"id": "k1"})
    async with scope(acme) as uow:
        assert await uow.idempotency.reserve(SCOPE, "db-idem-0001", "h1") == {"id": "k1"}
        with pytest.raises(AppError) as exc:
            await uow.idempotency.reserve(SCOPE, "db-idem-0001", "h2")
        assert exc.value.code == "idempotency_key_reused"


async def test_concurrent_reserve_only_one_wins(scope, tenants):
    acme = tenants["acme"]["tenant"]

    async def attempt():
        try:
            async with scope(acme) as uow:
                return await uow.idempotency.reserve(SCOPE, "db-idem-yaris", "h") is None
        except AppError as exc:
            return exc.code

    results = await asyncio.gather(*(attempt() for _ in range(5)))
    assert results.count(True) == 1
    assert set(results) - {True} == {"idempotency_in_progress"}


async def test_release_frees_key(scope, tenants):
    acme = tenants["acme"]["tenant"]
    async with scope(acme) as uow:
        await uow.idempotency.reserve(SCOPE, "db-idem-birak", "h")
    async with scope(acme) as uow:
        await uow.idempotency.release(SCOPE, "db-idem-birak")
    async with scope(acme) as uow:
        assert await uow.idempotency.reserve(SCOPE, "db-idem-birak", "h") is None


async def test_same_key_is_independent_per_tenant(scope, tenants):
    async with scope(tenants["acme"]["tenant"]) as uow:
        await uow.idempotency.reserve(SCOPE, "db-idem-ortak", "h-acme")
    async with scope(tenants["globex"]["tenant"]) as uow:
        assert await uow.idempotency.reserve(SCOPE, "db-idem-ortak", "h-globex") is None
