"""apps.portal_api repository'leri gerçek Postgres'te: kiracı izolasyonu ve dizin."""
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.shared.wiring.transaction import PgTenantScope
from hisar_core.config import get_settings
from hisar_core.db import tenant_session
from hisar_core.identity import Role
from hisar_core.limits import load_defaults
from hisar_core.permissions import permissions_for_role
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


@pytest.fixture(autouse=True)
async def _restore_seed_user(app_engine, tenants):
    """`touch_login` tohum kullanıcısının (`kc-acme`) e-postasını, izinlerini, gruplarını ve son giriş zamanını yeniden
    yazar; test sonunda tohumdaki değer birebir geri konur (`tests/fixtures/db.py::_seed_tenant`: owner izinleri, boş
    grup, `last_login_at` boş; onay sözleşmesi iki onaycı yönetici sayar)."""
    yield
    async with tenant_session(async_sessionmaker(app_engine), tenants["acme"]["tenant"]) as s:
        await s.execute(
            text("UPDATE users SET email = 'admin@acme.test', permissions = :p, groups = '{}', last_login_at = NULL "
                 "WHERE tenant_id = :t AND idp_subject = 'kc-acme'"),
            {"t": tenants["acme"]["tenant"], "p": sorted(permissions_for_role("owner"))},
        )


async def test_user_lookup_is_tenant_isolated(app_engine, tenants):
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    async with scope(tenants["acme"]["tenant"]) as uow:
        assert (await uow.users.get_by_subject("kc-acme")).role is Role.OWNER
        assert await uow.users.get_by_subject("kc-globex") is None      # başka kiracının kullanıcısı


async def test_touch_login_never_creates_member(app_engine, tenants):
    """ADR-015: üyelik yalnızca davetle; giriş satır oluşturmaz."""
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    async with scope(tenants["acme"]["tenant"]) as uow:
        assert await uow.users.touch_login("kc-davetsiz", "x@acme.test", frozenset()) is None
        assert await uow.users.get_by_subject("kc-davetsiz") is None


async def test_touch_login_keeps_existing_role(app_engine, tenants):
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    async with scope(tenants["acme"]["tenant"]) as uow:
        user = await uow.users.touch_login("kc-acme", "admin@acme.test", frozenset({"analytics.view"}))
        assert user.role is Role.OWNER and user.permissions == {"analytics.view"}


async def test_touch_login_projects_groups_from_token(app_engine, tenants):
    """YT2 K1: gruplar Keycloak'ın izdüşümü — talep varsa yazılır, yoksa (None) dokunulmaz."""
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    async with scope(tenants["acme"]["tenant"]) as uow:
        user = await uow.users.touch_login("kc-acme", "admin@acme.test", frozenset(), ("ik", "finans"))
        assert user.groups == ("finans", "ik")
        assert (await uow.users.touch_login("kc-acme", "admin@acme.test", frozenset())).groups == ("finans", "ik")
        assert (await uow.users.touch_login("kc-acme", "admin@acme.test", frozenset(), ())).groups == ()


async def test_tenant_repository_sees_only_own_row(app_engine, tenants):
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    async with scope(tenants["globex"]["tenant"]) as uow:
        t = await uow.tenants.get()
        limits = await uow.effective_limits()
    assert t.slug == "globex" and limits  # varsayılanlar dolu


async def test_directory_adapter(app_engine, tenants):
    directory = PgTenantDirectory(async_sessionmaker(app_engine))
    entry = await directory.by_org_alias("acme")
    assert entry.tenant_id == tenants["acme"]["tenant"]
    assert await directory.by_org_alias("yok") is None
    assert isinstance(await directory.active_count(), int)
