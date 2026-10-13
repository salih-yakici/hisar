"""sandbox `SandboxPolicy` (ANAYASA §9 sözleşme testi; HS adım 4a). Aynı testler sahteye ve Postgres uygulamasına.

Kullanıcı tarafı — harness (sandbox aracı) şuna dayanır: kurumun izin listesi tekil ve kararlı sırayla döner (kısıt
sınırında kesildiğinde hep aynı alanlar kalsın), yalnızca o kurumunki; kayıt yoksa boş (ağ kapalı). Sıranın kendisi
(veritabanı harmanlaması) sözleşme değildir.
"""
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.sandbox.adapters.pg_sandbox_policy import PgSandboxPolicy
from modules.sandbox.contract import SandboxPolicy
from portal_api.repositories.sandbox_domains import PgSandboxDomainRepository
from tests.contracts.sandbox.fakes import FakeSandboxPolicy

ADDED = ("pypi.org", "*.files.acme.example.com")


@pytest.fixture(params=["sahte", "postgres"])
async def seeded(request, app_engine, tenants):
    """acme'ye iki alan eklenir; tohum (tests/fixtures/db.py) her kiracıya bir alan verir. → (politika, acme,
    globex, acme'nin beklenen listesi, globex'in beklenen listesi)"""
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    expected_a = tuple(sorted(("api.acme.example.com", *ADDED)))
    expected_b = ("api.globex.example.com",)
    if request.param == "sahte":
        policy = FakeSandboxPolicy()
        policy.domains = {a: set(expected_a), b: set(expected_b)}
        yield policy, a, b, expected_a, expected_b
        return
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, a) as s:
        repo = PgSandboxDomainRepository(s, a)
        ids = [(await repo.add(d, None, "test")).id for d in ADDED]
    yield PgSandboxPolicy(sessions), a, b, expected_a, expected_b
    async with tenant_session(sessions, a) as s:
        for i in ids:
            await PgSandboxDomainRepository(s, a).delete(i)


async def test_tenant_list_unique_and_stable(seeded):
    policy, a, b, expected_a, expected_b = seeded
    p: SandboxPolicy = policy
    got = await p.list(a)
    assert sorted(got) == list(expected_a) and len(set(got)) == len(got)
    assert await p.list(a) == got
    assert await p.list(b) == expected_b


async def test_unknown_tenant_is_empty(seeded):
    policy, *_ = seeded
    assert await policy.list(uuid4()) == ()
