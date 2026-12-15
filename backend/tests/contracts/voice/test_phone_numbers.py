"""voice `PhoneNumbers` ve `PhoneDirectory` (TEL, ADR-106; ANAYASA §9 sözleşme testi). Gerçek `PhoneNumberService`
iki depoyla aynı testten geçer: sahte `FakePhoneBook` ve Postgres (`PgPhoneNumberStore` `hisar_ops` rolüyle,
`PgPhoneDirectory` uygulama rolüyle; göç 0119'un fonksiyonları).

Kullanıcı tarafı — ops-api komutu (adım 4b) ve telefon bileti (adım 7) şuna dayanır:
- atama numarayı kuruma ve o kurumun asistanına bağlar; çözümleme tam eşleşmedir, yalnızca açık numarayı döner;
- aynı kurumda yeniden atama asistanı değiştirir ve kapalı numarayı açar (`reassigned`); başka kurumdaki numara
  (kapalı da olsa) `phone_number_taken` 409;
- olmayan ya da başka kurumun asistanı, olmayan numarayı kapatma `not_found` 404; geçersiz numara ya da boş işlemi
  yapan `validation_error` 422;
- her yazma işlem kaydına ve kurumun denetim kaydına düşer (numaranın kendisi değil, kimliği);
- gösterge kurumun açık numaralarındaki asistanları görür, başka kurumunkini görmez.
"""
from __future__ import annotations

import random
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.voice.adapters.pg_phone import PgPhoneDirectory, PgPhoneNumberStore
from modules.voice.contract import PhoneDirectory, PhoneNumbers, PhoneRoute
from modules.voice.services.phone_numbers import PhoneNumberService
from tests.contracts.voice.fakes import FakePhoneBook


def _numbers() -> list[str]:
    base = random.randint(10_000_000, 99_999_999)
    return [f"9{base}{i}" for i in range(3)]


async def _second_assistant(owner_engine, tenant: UUID) -> UUID:
    aid = uuid4()
    async with tenant_session(async_sessionmaker(owner_engine), tenant) as s:
        await s.execute(text("INSERT INTO assistants (id, tenant_id, slug, name, definition) "
                             "VALUES (:id, :t, :slug, 'Telefon', '{}'::jsonb)"),
                        {"id": aid, "t": tenant, "slug": f"tel-{aid.hex[:8]}"})
    return aid


@pytest.fixture(params=["sahte", "postgres"])
async def book(request, tenants, owner_engine, ops_engine, app_engine):
    acme, globex = tenants["acme"], tenants["globex"]
    numbers = _numbers()
    if request.param == "sahte":
        second = uuid4()
        fake = FakePhoneBook({acme["tenant"]: {acme["assistant"], second}, globex["tenant"]: {globex["assistant"]}})

        async def events():
            return [(a, by) for nid, _t, a, by in fake.events]

        async def audit(tenant):
            return [(a, r, ref, by) for t, a, r, ref, by in fake.audit if t == tenant]
        yield SimpleNamespace(svc=PhoneNumberService(fake), directory=fake, numbers=numbers, second=second,
                              events=events, audit=audit)
        return
    second = await _second_assistant(owner_engine, acme["tenant"])

    async def pg_events():
        async with ops_engine.connect() as conn:
            rows = await conn.execute(text(
                "SELECT e.action, e.actor FROM voice_phone_number_events e JOIN voice_phone_numbers n "
                "ON n.id = e.number_id WHERE n.number = ANY(:n) ORDER BY e.at, e.action"), {"n": numbers})
            return [tuple(r) for r in rows]

    async def pg_audit(tenant):
        async with tenant_session(async_sessionmaker(owner_engine), tenant) as s:
            ids = (await s.execute(text("SELECT id::text FROM voice_phone_numbers WHERE number = ANY(:n)"),
                                   {"n": numbers})).scalars().all()
            rows = await s.execute(text(
                "SELECT action, resource, (detail->>'ref')::uuid, detail->>'by' FROM audit_log "
                "WHERE tenant_id = :t AND resource = ANY(:ids) ORDER BY id"), {"t": tenant, "ids": list(ids)})
            return [tuple(r) for r in rows]
    try:
        yield SimpleNamespace(svc=PhoneNumberService(PgPhoneNumberStore(ops_engine)),
                              directory=PgPhoneDirectory(async_sessionmaker(app_engine, expire_on_commit=False)),
                              numbers=numbers, second=second, events=pg_events, audit=pg_audit)
    finally:
        async with owner_engine.begin() as conn:
            await conn.execute(text("DELETE FROM voice_phone_numbers WHERE number = ANY(:n)"), {"n": numbers})
            await conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(acme["tenant"])})
            await conn.execute(text("DELETE FROM assistants WHERE tenant_id = :t AND id = :a"),
                               {"t": acme["tenant"], "a": second})


async def _fails(call, expected: tuple[str, int]) -> None:
    with pytest.raises(AppError) as e:
        await call
    assert (e.value.code, e.value.status) == expected


async def test_assign_resolve_reassign_disable_with_events_and_audit(book, tenants):
    s: PhoneNumbers = book.svc
    d: PhoneDirectory = book.directory
    acme, globex = tenants["acme"], tenants["globex"]
    one, two, _ = book.numbers

    first = await s.assign("ops:ali", f" {one} ", acme["tenant"], acme["assistant"])
    assert (first.number, first.tenant_id, first.assistant_id, first.enabled, first.created_by) == (
        one, acme["tenant"], acme["assistant"], True, "ops:ali")
    assert await d.resolve(one) == PhoneRoute(first.id, acme["tenant"], acme["assistant"])
    assert await d.resolve(one[:-1]) is None and await d.resolve(one + "1") is None      # tam eşleşme
    assert await d.resolve(f"+{one}") is None
    other = await s.assign("ops:ali", two, globex["tenant"], globex["assistant"])
    assert [n.number for n in await s.list(acme["tenant"]) if n.number in book.numbers] == [one]
    assert {n.number for n in await s.list() if n.number in book.numbers} == {one, two}

    moved = await s.assign("ops:ayse", one, acme["tenant"], book.second)                 # aynı kurumda yeniden atama
    assert (moved.id, moved.assistant_id, moved.created_by) == (first.id, book.second, "ops:ali")
    assert await d.resolve(one) == PhoneRoute(first.id, acme["tenant"], book.second)
    assert book.second in await d.assistant_refs(acme["tenant"])

    closed = await s.disable("ops:ali", one)
    assert (closed.id, closed.enabled) == (first.id, False)
    assert await d.resolve(one) is None
    await _fails(s.assign("ops:ali", one, globex["tenant"], globex["assistant"]),        # kapalı da başka kuruma geçmez
                 ("phone_number_taken", 409))
    await _fails(s.assign("ops:ali", two, acme["tenant"], acme["assistant"]), ("phone_number_taken", 409))
    reopened = await s.assign("ops:ali", one, acme["tenant"], acme["assistant"])
    assert (reopened.id, reopened.enabled) == (first.id, True)

    assert await book.events() == [("assigned", "ops:ali"), ("assigned", "ops:ali"), ("reassigned", "ops:ayse"),
                                   ("disabled", "ops:ali"), ("reassigned", "ops:ali")]
    assert await book.audit(acme["tenant"]) == [
        ("voice.phone_assigned", str(first.id), acme["assistant"], "ops:ali"),
        ("voice.phone_reassigned", str(first.id), book.second, "ops:ayse"),
        ("voice.phone_disabled", str(first.id), book.second, "ops:ali"),
        ("voice.phone_reassigned", str(first.id), acme["assistant"], "ops:ali")]
    assert await book.audit(globex["tenant"]) == [("voice.phone_assigned", str(other.id), globex["assistant"],
                                                   "ops:ali")]


async def test_rejections_write_nothing(book, tenants):
    s: PhoneNumbers = book.svc
    acme, globex = tenants["acme"], tenants["globex"]
    one, _, three = book.numbers
    await _fails(s.assign("ops:ali", one, acme["tenant"], globex["assistant"]), ("not_found", 404))   # başka kurumun
    await _fails(s.assign("ops:ali", one, acme["tenant"], uuid4()), ("not_found", 404))
    await _fails(s.assign("ops:ali", one, uuid4(), acme["assistant"]), ("not_found", 404))           # olmayan kurum
    for bad in ("0123", "12", "1" * 16, "12a4", "+905321234567", "", "١٢٣"):
        await _fails(s.assign("ops:ali", bad, acme["tenant"], acme["assistant"]), ("validation_error", 422))
    await _fails(s.assign("  ", one, acme["tenant"], acme["assistant"]), ("validation_error", 422))
    await _fails(s.assign("o" * 201, one, acme["tenant"], acme["assistant"]), ("validation_error", 422))
    await _fails(s.disable("ops:ali", three), ("not_found", 404))
    await _fails(s.disable("ops:ali", "0123"), ("validation_error", 422))
    assert [n for n in await s.list() if n.number in book.numbers] == []
    assert await book.events() == []
    assert await book.audit(acme["tenant"]) == []


async def test_directory_sees_only_the_tenants_enabled_numbers(book, tenants):
    s: PhoneNumbers = book.svc
    d: PhoneDirectory = book.directory
    acme, globex = tenants["acme"], tenants["globex"]
    one, two, three = book.numbers
    await s.assign("ops:ali", one, acme["tenant"], acme["assistant"])
    await s.assign("ops:ali", two, acme["tenant"], book.second)
    await s.assign("ops:ali", three, globex["tenant"], globex["assistant"])
    await s.disable("ops:ali", two)
    acme_refs, globex_refs = await d.assistant_refs(acme["tenant"]), await d.assistant_refs(globex["tenant"])
    assert acme["assistant"] in acme_refs and book.second not in acme_refs               # kapalı numara sayılmaz
    assert globex["assistant"] not in acme_refs and acme["assistant"] not in globex_refs
    assert globex["assistant"] in globex_refs
