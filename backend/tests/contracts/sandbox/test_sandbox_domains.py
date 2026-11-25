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


async def test_add_many_skips_with_reason_and_respects_limit(domains):
    """IE: toplu eklemede geçersiz / var olan / yinelenen atlanır; sınırı aşan istekte hiçbiri eklenmez."""
    svc, a, b = domains
    s: SandboxDomains = svc
    tag = uuid4().hex[:6]
    first = await s.add(a, f"var-{tag}.com", None, "test")
    with pytest.raises(AppError) as e:                                    # sınır 3: tohum + var + 3 yeni aşar
        await s.add_many(a, [f"x{i}-{tag}.com" for i in range(3)], None, "test")
    assert e.value.code == "sandbox_domain_limit_reached"
    assert e.value.details[0] == {"field": "limit", "issue": "3"}
    assert [d.domain for d in await s.list(a)].count(f"x0-{tag}.com") == 0
    room = 3 - len(await s.list(a))
    done = await s.add_many(a, [f"https://Yeni-{tag}.com/", "10.0.0.5", "", f"var-{tag}.com", f"yeni-{tag}.com",
                                *[f"z{i}-{tag}.com" for i in range(room - 1)]], " toplu ", "test")
    assert [d.domain for d in done.added][0] == f"yeni-{tag}.com" and len(done.added) == room
    assert {(x.domain, x.reason) for x in done.skipped} == {("10.0.0.5", "invalid"), (f"var-{tag}.com", "exists"),
                                                             (f"yeni-{tag}.com", "duplicate")}
    assert all(d.note == "toplu" for d in done.added)
    assert f"yeni-{tag}.com" not in [d.domain for d in await s.list(b)]
    await s.delete(a, first.id, "test")



async def test_list_must_fit_the_session_token(app_engine, tenants):
    """IE: sayı sınırının yanında toplam uzunluk — belirtece sığmayan liste reddedilir (details.reason = size)."""
    from modules.sandbox.domain.egress import HEADER_BUDGET, header_size

    class Many:
        async def get(self, tenant_id, limit):
            return 10_000
    svc = SandboxDomainsService(FakeDomainStore(), Many())
    t = tenants["acme"]["tenant"]

    def long(i: int) -> str:
        return f"{i:04d}" + "a" * 59 + "." + "b" * 63 + "." + "c" * 63 + ".com"

    names = []
    while header_size([*names, long(len(names))]) <= HEADER_BUDGET:
        names.append(long(len(names)))
    done = await svc.add_many(t, names, None, "test")
    assert len(done.added) == len(names)
    for call in (svc.add(t, long(len(names)), None, "test"), svc.add_many(t, [long(len(names))], None, "test")):
        with pytest.raises(AppError) as e:
            await call
        assert e.value.code == "sandbox_domain_limit_reached" and e.value.details == [{"field": "reason",
                                                                                       "issue": "size"}]



async def test_block_list_and_mode(domains):
    """IE: engel listesi ayrı tür (aynı ad iki listede olabilir, sınır tür başına); kip değişir, geçersiz kip ve tür
    reddedilir, öteki kurum etkilenmez."""
    svc, a, b = domains
    s: SandboxDomains = svc
    tag = uuid4().hex[:6]
    allow = await s.add(a, f"ikisi-{tag}.com", None, "test")
    block = await s.add(a, f"ikisi-{tag}.com", None, "test", "block")
    assert (allow.kind, block.kind) == ("allow", "block")
    with pytest.raises(AppError) as e:
        await s.add(a, f"ikisi-{tag}.com", None, "test", "block")
    assert e.value.code == "sandbox_domain_exists"
    done = await s.add_many(a, [f"b1-{tag}.com", f"b2-{tag}.com"], None, "test", "block")   # sınır tür başına
    assert {d.kind for d in done.added} == {"block"}
    for bad in (s.add(a, "x.com", None, "test", "deny"), s.set_mode(a, "kapali", "test")):
        with pytest.raises(AppError) as e:
            await bad
        assert e.value.code == "validation_error"
    assert await s.mode(a) == "allowlist"
    assert await s.set_mode(a, "open", "test") == "open"
    assert (await s.mode(a), await s.mode(b)) == ("open", "allowlist")
    await s.set_mode(a, "allowlist", "test")
    for d in [allow, block, *done.added]:
        await s.delete(a, d.id, "test")



async def test_postgres_mode_change_is_audited_once(app_engine, tenants):
    a = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    svc = SandboxDomainsService(PgDomainStore(sessions, PgAuditLog), Limits())
    for mode in ("open", "open", "allowlist"):                          # aynı kipe ikinci kez: kayıt yok
        await svc.set_mode(a, mode, "test")
    async with app_engine.connect() as conn:
        await conn.execute(text("SELECT set_config('app.tenant_id', :t, false)"), {"t": str(a)})
        rows = (await conn.execute(text("""SELECT detail FROM audit_log WHERE tenant_id = :t
                                           AND action = 'sandbox.internet_mode_changed' ORDER BY created_at DESC
                                           LIMIT 2"""), {"t": a})).scalars().all()
    assert [(r["from"], r["to"]) for r in rows] == [("open", "allowlist"), ("allowlist", "open")]
