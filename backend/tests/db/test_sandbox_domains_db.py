"""ADR-053: sandbox ağ izin listesi — kiracı ayrımı (RLS), tekillik, agent-service okuyucusu."""
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from agent_service.adapters.sandbox_domains_db import DbSandboxDomains
from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from portal_api.repositories.sandbox_domains import PgSandboxDomainRepository


async def test_tenant_isolation_and_uniqueness(app_engine, tenants):
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    async with tenant_session(sessions, a) as s:
        repo = PgSandboxDomainRepository(s, a)
        added = await repo.add("pypi.org", "paket", "u-1")
        with pytest.raises(AppError) as dup:
            await repo.add("pypi.org", None, "u-1")
        assert dup.value.code == "sandbox_domain_exists"
    assert set(await DbSandboxDomains(sessions).list(a)) == {"api.acme.example.com", "pypi.org"}
    assert await DbSandboxDomains(sessions).list(b) == ("api.globex.example.com",)
    async with tenant_session(sessions, b) as s:
        assert await PgSandboxDomainRepository(s, b).delete(added.id) is None      # başka kiracının satırı
    async with tenant_session(sessions, a) as s:
        assert await PgSandboxDomainRepository(s, a).delete(added.id) == "pypi.org"
