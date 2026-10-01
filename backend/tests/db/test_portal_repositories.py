"""portal_api repository'leri gerçek Postgres'te: kiracı izolasyonu ve dizin."""
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.config import get_settings
from hisar_core.identity import Role
from hisar_core.limits import load_defaults
from portal_api.repositories.directory import PgTenantDirectory
from portal_api.repositories.uow import PgTenantScope

DEFAULTS = load_defaults(get_settings().limits_file)


async def test_user_lookup_is_tenant_isolated(app_engine, tenants):
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS)
    async with scope(tenants["acme"]["tenant"]) as uow:
        assert (await uow.users.get_by_subject("kc-acme")).role is Role.OWNER
        assert await uow.users.get_by_subject("kc-globex") is None      # başka kiracının kullanıcısı


async def test_record_login_creates_member_once(app_engine, tenants):
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS)
    acme = tenants["acme"]["tenant"]
    async with scope(acme) as uow:
        first = await uow.users.record_login("kc-yeni", "yeni@acme.test")
    async with scope(acme) as uow:
        again = await uow.users.record_login("kc-yeni", "yeni2@acme.test")
    assert first.id == again.id and again.role is Role.MEMBER and again.email == "yeni2@acme.test"


async def test_record_login_keeps_existing_role(app_engine, tenants):
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS)
    async with scope(tenants["acme"]["tenant"]) as uow:
        assert (await uow.users.record_login("kc-acme", "admin@acme.test")).role is Role.OWNER


async def test_tenant_repository_sees_only_own_row(app_engine, tenants):
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS)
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
