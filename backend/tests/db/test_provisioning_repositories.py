"""1.1.3 repository'leri gerçek Postgres'te: başvuru, durum geçişi, operatör dizini, kilit."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.repositories.uow import PgTenantScope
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
from modules.platform.adapters.pg_ops import PgOpsDirectory, PgProvisioningLock
from modules.platform.domain.tenant import TenantStatus
from modules.studio.adapters.pg_tables import PgStudioTables

DEFAULTS = load_defaults(get_settings().limits_file)


@pytest.fixture
def scope(app_engine):
    return PgTenantScope(async_sessionmaker(app_engine, expire_on_commit=False), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)


async def _apply(scope, slug):
    tid = uuid.uuid4()
    async with scope(tid) as uow:
        t = await uow.tenants.create(f"{slug} AŞ", slug, requested_by=f"kc-{slug}",
                                     requester_email=f"basvuran@{slug}.com.tr")
        await uow.users.create(f"kc-{slug}", f"{slug}@x.test", Role.OWNER)
        await uow.audit.append("tenant.signup_requested", resource=slug)
    return t


async def test_create_as_app_role_with_audit(scope, app_sessions, tenants):
    t = await _apply(scope, "basvuru-a")
    assert t.status is TenantStatus.PENDING_APPROVAL
    async with scope(t.id) as uow:
        assert [u.subject for u in await uow.users.with_role(Role.OWNER)] == ["kc-basvuru-a"]
        n = (await uow.tenants._s.execute(text("SELECT count(*) FROM audit_log WHERE resource = 'basvuru-a'"))).scalar()
    assert n == 1


async def test_slug_taken_maps_to_error_and_rolls_back(scope, tenants):
    tid = uuid.uuid4()
    with pytest.raises(AppError) as exc:
        async with scope(tid) as uow:
            await uow.tenants.create("Kopya", "acme", requested_by="kc-kopya")
    assert exc.value.code == "slug_taken"
    async with scope(tid) as uow:
        assert await uow.tenants.get() is None


async def test_transition_is_conditional(scope, tenants):
    t = await _apply(scope, "basvuru-b")
    async with scope(t.id) as uow:
        assert await uow.tenants.transition({TenantStatus.PENDING_APPROVAL}, TenantStatus.PROVISIONING)
        assert not await uow.tenants.transition({TenantStatus.PENDING_APPROVAL}, TenantStatus.ACTIVE)
        await uow.tenants.set_idp_org("org-b")
        await uow.tenants.set_litellm_team("team-b")
        assert await uow.tenants.litellm_team() == "team-b"


async def test_cannot_transition_other_tenant(scope, tenants):
    """Kapsam acme iken globex'in durumu değişmez (RLS + açık filtre)."""
    async with scope(tenants["acme"]["tenant"]) as uow:
        uow.tenants._tenant_id = tenants["globex"]["tenant"]   # hatalı kodu taklit et
        assert not await uow.tenants.transition(set(TenantStatus), TenantStatus.SUSPENDED)


async def test_ops_directory_reads_with_ops_role(ops_engine, scope, tenants):
    await _apply(scope, "basvuru-c")
    pending = {r["slug"]: r for r in await PgOpsDirectory(ops_engine).list(TenantStatus.PENDING_APPROVAL)}
    assert pending["basvuru-c"]["name"] == "basvuru-c AŞ"                   # kör onay yok (Z10)
    assert pending["basvuru-c"]["requester_email_domain"] == "basvuru-c.com.tr"


@pytest.mark.parametrize("table", ["tenants", "users", "chunks", "documents", "audit_log", "limits"])
async def test_ops_role_has_no_access_to_tenant_data(ops_engine, tenants, table):
    """Ö3: operatör bağlantısı sızsa da kiracı verisi okunamaz — app.tenant_id ayarlasa bile."""
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ops_engine.begin() as conn:
            await conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"),
                               {"t": str(tenants["acme"]["tenant"])})
            await conn.execute(text(f"SELECT count(*) FROM {table}"))


async def test_provisioning_lock_is_exclusive(app_engine):
    lock = PgProvisioningLock(app_engine)
    async with lock():
        with pytest.raises(AppError) as exc:
            async with lock():
                pass
        assert exc.value.code == "provisioning_in_progress"
    async with lock():     # bırakıldıktan sonra yeniden alınabilir
        pass



async def test_one_open_application_enforced_by_db(scope, tenants):
    """Z10 yarışı: aynı kullanıcıdan ikinci açık başvuru veritabanında reddedilir."""
    await _apply(scope, "yaris-a")
    with pytest.raises(AppError) as exc:
        async with scope(uuid.uuid4()) as uow:
            await uow.tenants.create("B", "yaris-b", requested_by="kc-yaris-a")
    assert exc.value.code == "signup_pending"


async def test_concurrent_applications_only_one_wins(scope, tenants):
    import asyncio

    async def apply(slug):
        try:
            async with scope(uuid.uuid4()) as uow:
                await uow.tenants.create(slug, slug, requested_by="kc-eszamanli")
            return "ok"
        except AppError as exc:
            return exc.code

    results = await asyncio.gather(*(apply(f"eszamanli-{i}") for i in range(4)))
    assert results.count("ok") == 1 and set(results) - {"ok"} == {"signup_pending"}


async def test_release_slug_frees_it_and_directory_shows_details(scope, ops_engine, tenants):
    t = await _apply(scope, "serbest")
    async with scope(t.id) as uow:
        await uow.tenants.transition({TenantStatus.PENDING_APPROVAL}, TenantStatus.REJECTED)
        await uow.tenants.release_slug()
    await _apply(scope, "serbest-2")
    async with scope(uuid.uuid4()) as uow:                      # aynı kısa ad yeniden alınabilir
        await uow.tenants.create("Yeni", "serbest", requested_by="kc-baska")
    rows = {r["slug"]: r for r in await PgOpsDirectory(ops_engine).list()}
    assert any(s.startswith("serbest~reddedildi~") for s in rows)
    assert rows["serbest-2"]["name"] == "serbest-2 AŞ"
