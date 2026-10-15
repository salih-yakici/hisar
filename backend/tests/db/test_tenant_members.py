"""Üyelik dizini (ADR-015): users → tenant_members izdüşümü, tek kiracı kuralı."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.config import get_settings
from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import load_defaults
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.platform.adapters.pg_signup_directory import PgTenantDirectory
from modules.studio.adapters.pg_tables import PgStudioTables

DEFAULTS = load_defaults(get_settings().limits_file)


@pytest.fixture
def scope(app_engine):
    return PgTenantScope(async_sessionmaker(app_engine, expire_on_commit=False), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)


@pytest.fixture
def directory(app_engine):
    return PgTenantDirectory(async_sessionmaker(app_engine))


async def _set_status(owner_engine, tenant_id, status):
    """Durumu doğrudan kurar (sahip rolü): hisar_app yalnızca geçerli geçişleri yazabilir (göç 0016)."""
    from hisar_core.db import tenant_session

    async with tenant_session(async_sessionmaker(owner_engine), tenant_id) as s:
        await s.execute(text("UPDATE tenants SET status = :s WHERE id = :t"), {"s": status, "t": tenant_id})


async def test_member_resolves_only_when_tenant_approved(scope, directory, tenants, owner_engine):
    acme = tenants["acme"]["tenant"]
    async with scope(acme) as uow:
        await uow.users.create("kc-uye-1", "uye1@acme.test", Role.MEMBER)
    await _set_status(owner_engine, acme, "pending_approval")
    assert await directory.tenant_for_subject("kc-uye-1") is None        # başvuru: bağlanmaz
    for status in ("active", "suspended"):
        await _set_status(owner_engine, acme, status)
        entry = await directory.tenant_for_subject("kc-uye-1")
        assert entry.tenant_id == acme and entry.status == status
    await _set_status(owner_engine, acme, "active")


async def test_one_tenant_per_person(scope, tenants):
    async with scope(tenants["acme"]["tenant"]) as uow:
        await uow.users.create("kc-iki-kiraci", "kisi@acme.test", Role.MEMBER)
    with pytest.raises(AppError) as exc:
        async with scope(tenants["globex"]["tenant"]) as uow:
            await uow.users.create("kc-iki-kiraci", "kisi@globex.test", Role.MEMBER)
    assert exc.value.code == "user_in_other_tenant"


async def test_same_email_twice_in_tenant(scope, tenants):
    async with scope(tenants["acme"]["tenant"]) as uow:
        await uow.users.create("kc-e1", "ayni@acme.test", Role.MEMBER)
    with pytest.raises(AppError) as exc:
        async with scope(tenants["acme"]["tenant"]) as uow:
            await uow.users.create("kc-e2", "ayni@acme.test", Role.MEMBER)
    assert exc.value.code == "user_exists"


async def test_delete_removes_membership(scope, directory, tenants):
    acme = tenants["acme"]["tenant"]
    async with scope(acme) as uow:
        u = await uow.users.create("kc-gidecek", "gidecek@acme.test", Role.MEMBER)
    assert await directory.tenant_for_subject("kc-gidecek") is not None
    async with scope(acme) as uow:
        await uow.users.delete(u.id)
    assert await directory.tenant_for_subject("kc-gidecek") is None
    async with scope(tenants["globex"]["tenant"]) as uow:      # artık başka kiracıya katılabilir
        await uow.users.create("kc-gidecek", "gidecek@globex.test", Role.MEMBER)


async def test_cross_tenant_user_ops_are_noops(scope, tenants):
    """acme kapsamında globex kullanıcısının id'si: görünmez, güncellenmez, silinmez."""
    async with scope(tenants["globex"]["tenant"]) as uow:
        target = await uow.users.get_by_subject("kc-globex")
    async with scope(tenants["acme"]["tenant"]) as uow:
        assert await uow.users.get(target.id) is None
        await uow.users.delete(target.id)
    async with scope(tenants["globex"]["tenant"]) as uow:
        assert await uow.users.get(target.id) is not None


async def test_app_cannot_read_members_table(app_engine):
    with pytest.raises(DBAPIError, match="permission denied"):
        async with app_engine.connect() as conn:
            await conn.execute(text("SELECT * FROM tenant_members"))
