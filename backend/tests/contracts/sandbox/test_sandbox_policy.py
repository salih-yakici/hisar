"""sandbox `SandboxPolicy` (ANAYASA §9 sözleşme testi; HS adım 4a). Aynı testler sahteye ve Postgres uygulamasına.

Kullanıcı tarafı — harness (sandbox aracı) şuna dayanır: kurumun izin listesi tekil ve kararlı sırayla döner (kısıt
sınırında kesildiğinde hep aynı alanlar kalsın), yalnızca o kurumunki; kayıt yoksa boş (ağ kapalı). Sıranın kendisi
(veritabanı harmanlaması) sözleşme değildir.
"""
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from modules.platform.adapters.pg_audit import PgAuditLog
from modules.sandbox.adapters.pg_domains import PgDomainStore
from modules.sandbox.adapters.pg_sandbox_policy import PgSandboxPolicy
from modules.sandbox.contract import SandboxPolicy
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
    store = PgDomainStore(sessions, PgAuditLog)
    ids = [(await store.add(a, d, None, "test")).id for d in ADDED]
    yield PgSandboxPolicy(sessions), a, b, expected_a, expected_b
    for i in ids:
        await store.delete(a, i, "test")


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


@pytest.fixture(params=["sahte", "postgres"])
async def open_mode(request, app_engine, tenants):
    """IE: acme açık kipte, bir engel; izin listesi satırları yerinde (etkisiz)."""
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    if request.param == "sahte":
        policy = FakeSandboxPolicy()
        policy.domains = {a: {"api.acme.example.com"}, b: {"api.globex.example.com"}}
        policy.blocked, policy.open = {a: {"*.reklam.com"}}, {a}
        yield policy, a
        return
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    store = PgDomainStore(sessions, PgAuditLog)
    blocked = await store.add(a, "*.reklam.com", None, "test", "block")
    await store.set_mode(a, "open", "test")
    yield PgSandboxPolicy(sessions), a
    await store.set_mode(a, "allowlist", "test")
    await store.delete(a, blocked.id, "test")


async def test_open_mode_sends_star_and_blocks(open_mode, tenants):
    policy, a = open_mode
    assert await policy.list(a) == ("*", "!*.reklam.com")
    assert await policy.list(tenants["globex"]["tenant"]) == ("api.globex.example.com",)   # öteki kurum etkilenmez
