"""sandbox `SandboxDomains` (ANAYASA §9 sözleşme testi; M1 adım 2). Aynı testler sahte depoya ve Postgres'e.

Kullanıcı tarafı — portalın izin listesi ekranı şuna dayanır: girdi normalleştirilir, geçersiz biçim
`sandbox_domain_invalid`, aynısı `sandbox_domain_exists`, sınırda `sandbox_domain_limit_reached`; liste yalnızca
o kurumun; başka kurumun satırı silinemez (`not_found`); ekleme ve silme denetime yazılır.
"""
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.sandbox.adapters.pg_domains import PgDomainStore
from modules.sandbox.contract import SandboxDomains
from modules.sandbox.services.domains import SandboxDomainsService
from tests.contracts.sandbox.fakes import FakeDomainStore


class Limits:
    async def get(self, tenant_id, limit):
        assert limit is Limit.SANDBOX_DOMAINS_PER_TENANT
        return 3


@pytest.fixture(params=["sahte", "postgres"])
async def domains(request, app_engine, tenants):
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    if request.param == "sahte":
        yield SandboxDomainsService(FakeDomainStore(), Limits()), a, b
        return
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    svc = SandboxDomainsService(PgDomainStore(sessions, PgAuditLog), Limits())
    yield svc, a, b
    for tenant in (a, b):                    # tohumdaki satır (tests/fixtures/db.py) kalır
        for d in await svc.list(tenant):
            if d.created_by == "test":
                await svc.delete(tenant, d.id, "test")


async def test_normalizes_rejects_and_isolates(domains):
    svc, a, b = domains
    s: SandboxDomains = svc
    for bad in ("10.0.0.5", "localhost", "db.internal", "https://a.com/x", "a.*.com", "api.firma.com:8443"):
        with pytest.raises(AppError) as e:
            await s.add(a, bad, None, "test")
        assert e.value.code == "sandbox_domain_invalid", bad
    added = await s.add(a, " HTTPS://PyPI.org/ ", "  paket   indeksi ", "test")
    assert (added.domain, added.note, added.created_by) == ("pypi.org", "paket indeksi", "test")
    with pytest.raises(AppError) as e:
        await s.add(a, "pypi.org", None, "test")
    assert e.value.code == "sandbox_domain_exists"
    assert "pypi.org" in [d.domain for d in await s.list(a)]
    assert "pypi.org" not in [d.domain for d in await s.list(b)]
    with pytest.raises(AppError) as e:
        await s.delete(b, added.id, "test")                                  # başka kurumun satırı
    assert e.value.code == "not_found"
    await s.delete(a, added.id, "test")
    assert "pypi.org" not in [d.domain for d in await s.list(a)]


async def test_limit(domains):
    svc, a, _ = domains
    existing = len(await svc.list(a))
    for i in range(3 - existing):
        await svc.add(a, f"alan{i}-{uuid4().hex[:6]}.com", None, "test")
    with pytest.raises(AppError) as e:
        await svc.add(a, "fazla.com", None, "test")
    assert e.value.code == "sandbox_domain_limit_reached"


async def test_postgres_writes_audit_in_same_transaction(app_engine, tenants):
    a = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    svc = SandboxDomainsService(PgDomainStore(sessions, PgAuditLog), Limits())
    added = await svc.add(a, f"denetim-{uuid4().hex[:6]}.com", None, "test")
    await svc.delete(a, added.id, "test")
    async with app_engine.connect() as conn:
        await conn.execute(text("SELECT set_config('app.tenant_id', :t, false)"), {"t": str(a)})
        actions = (await conn.execute(text("""SELECT action FROM audit_log WHERE tenant_id = :t AND resource = :r
                                              ORDER BY created_at"""), {"t": a, "r": str(added.id)})).scalars().all()
    assert actions == ["sandbox_domain.added", "sandbox_domain.removed"]
