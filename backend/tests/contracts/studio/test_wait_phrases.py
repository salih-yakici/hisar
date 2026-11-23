"""studio sözleşmesi: bekleme ifadeleri (göç 0096) — `TenantWaitPhrases` (kurum ayarı), `CentralWaitPhrasesAdmin`
(operatör konsolu) ve `WaitPhraseSource` (koşu ve görüşme; önbellekli) (ANAYASA §9 sözleşme testi; DZ3 A1). Gerçek
servisler sahte depolarla (`FakeTenantWaitPhraseStore`, `FakeCentralWaitPhrases`) ve Postgres depolarıyla
(`PgTenantWaitPhrases` uygulama rolü + denetim, `PgCentralWaitPhrases` `hisar_ops`) aynı testten geçer.

Kullanıcı tarafı — modüllerin dayandığı davranış:
- TenantWaitPhrases (portal Ayarlar): liste `WAIT_KINDS` sırasıyla, her türde merkezi varsayılan ve kurumun ifadesi
  (yoksa None); kaydetme temizlenmiş değeri döner, ikisi de boşsa varsayılana döner; ses türünde durum satırı yok
  sayılır; yalnızca `studio.assistants.manage` yazar (üyeye 403); bilinmeyen tür 404; kurum başına.
- CentralWaitPhrasesAdmin (ops konsolu): satırlar sabit (bütün türler), `WAIT_KINDS` sırasıyla; araç türünde durum
  satırı zorunlu (422), güncelleyen operatör `updated_by`'da.
- WaitPhraseSource (harness koşusu, voice görüşme bileti): her tür için geçerli ifade — kurumun alanı merkezi
  varsayılanın önüne geçer, alan alan; değişiklik en geç önbellek süresinde (60 sn) görünür; kurum başına.
"""
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.studio.adapters.cached_wait_phrases import CachedWaitPhrases
from modules.studio.adapters.pg_wait_phrases import PgCentralWaitPhrases, PgTenantWaitPhrases
from modules.studio.contract import (
    WAIT_KINDS,
    CentralWaitPhrasesAdmin,
    TenantWaitPhrases,
    WaitPhrase,
    WaitPhraseSource,
)
from modules.studio.services.wait_phrases import CentralWaitPhrasesService, TenantWaitPhrasesService
from tests.contracts.studio.fakes import FakeCentralWaitPhrases, FakeTenantWaitPhraseStore


class _Tenants:
    """Sağlayıcı: kurum deposu (sahte ya da Postgres) ve iki kurum."""

    def __init__(self, kind: str, app_engine=None, tenants=None) -> None:
        self.kind = kind
        if kind == "sahte":
            self.store, self.acme, self.globex = FakeTenantWaitPhraseStore(), uuid4(), uuid4()
            self._sessions = None
        else:
            self._sessions = async_sessionmaker(app_engine, expire_on_commit=False)
            self.store = PgTenantWaitPhrases(self._sessions, PgAuditLog)
            self.acme, self.globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]

    def actor(self, tenant=None, role=Role.OWNER) -> Principal:
        return Principal(tenant or self.acme, Actor.USER, "kc-acme", role)

    async def audited(self, tenant) -> list[str]:
        if self._sessions is None:
            return [a for t, a, _ in self.store.audit if t == tenant]
        async with tenant_session(self._sessions, tenant) as s:
            return list((await s.execute(text("""SELECT action FROM audit_log WHERE tenant_id = :t
                                                  AND action LIKE 'tenant.wait_phrases%' ORDER BY id"""),
                                         {"t": tenant})).scalars())

    async def clear(self) -> None:
        for t in (self.acme, self.globex):
            for kind in WAIT_KINDS:
                await self.store.reset(t, kind, "test")


@pytest.fixture(params=["sahte", "postgres"])
async def tenants_side(request, app_engine, tenants):
    side = _Tenants("sahte") if request.param == "sahte" else _Tenants("postgres", app_engine, tenants)
    await side.clear()
    yield side
    await side.clear()


async def test_tenant_wait_phrases_save_reset_and_isolation(tenants_side):
    side = tenants_side
    svc: TenantWaitPhrases = TenantWaitPhrasesService(side.store)
    owner = side.actor()
    rows = await svc.list(owner)
    assert [r.kind for r in rows] == list(WAIT_KINDS)
    assert all(r.status_line is None and r.phrases is None and r.updated_at is None for r in rows)
    assert all(r.default_phrases for r in rows)
    assert all((r.default_status is None) == (r.kind in ("waiting", "silence", "farewell")) for r in rows)
    audited_before = len(await side.audited(side.acme))

    p = await svc.save(owner, "documents", "  Dosyalarda   arıyor ", [" Dosyalara bakıyorum. ", ""])
    assert (p.kind, p.status_line, p.phrases) == ("documents", "Dosyalarda arıyor", ("Dosyalara bakıyorum.",))
    assert p.updated_at is not None and p.default_status == rows[0].default_status
    p = await svc.save(owner, "silence", "yok sayılır", ["Hâlâ orada mısınız?"])          # ses türü: durum yok
    assert (p.status_line, p.phrases) == (None, ("Hâlâ orada mısınız?",))
    p = await svc.save(owner, "system", "Sistemi yokluyor", None)                        # yalnızca durum satırı
    assert (p.status_line, p.phrases) == ("Sistemi yokluyor", None)
    assert [r.phrases for r in await svc.list(side.actor(side.globex))
            if r.kind in ("documents", "silence")] == [None, None]                       # başka kurum etkilenmez

    p = await svc.save(owner, "documents", None, None)                                   # ikisi de boş: sıfırla
    assert (p.status_line, p.phrases, p.updated_at) == (None, None, None)
    assert (await svc.reset(owner, "silence")).phrases is None
    assert (await svc.reset(owner, "silence")).phrases is None                           # satırsız: sessizce
    audited = (await side.audited(side.acme))[audited_before:]
    assert audited == ["tenant.wait_phrases_changed"] * 3 + ["tenant.wait_phrases_reset"] * 2

    member = side.actor(role=Role.MEMBER)
    assert len(await svc.list(member)) == len(WAIT_KINDS)                                 # üye okur
    with pytest.raises(AppError) as e:
        await svc.save(member, "documents", None, ["x"])
    assert (e.value.code, e.value.status) == ("forbidden", 403)
    with pytest.raises(AppError) as e:
        await svc.reset(member, "documents")
    assert e.value.status == 403
    for call in (svc.save(owner, "spor", None, ["x"]), svc.reset(owner, "spor")):
        with pytest.raises(AppError) as e:
            await call
        assert e.value.status == 404
    with pytest.raises(AppError) as e:
        await svc.save(owner, "documents", None, ["x" * 500])
    assert (e.value.code, e.value.status) == ("validation_error", 422)


async def test_wait_phrase_source_merges_field_by_field_and_caches(tenants_side):
    side = tenants_side
    clock = [0.0]
    source: WaitPhraseSource = CachedWaitPhrases(side.store, ttl_s=60, clock=lambda: clock[0])
    central = await side.store.central()
    before = await source.effective(side.acme)
    assert set(before) == set(WAIT_KINDS)
    assert before["documents"] == WaitPhrase("documents", central["documents"].status_line, central["documents"].phrases)
    await side.store.save(side.acme, "documents", None, ("Dosyalara bakıyorum efendim.",), "kc-acme")
    assert (await source.effective(side.acme))["documents"] == before["documents"]        # önbellek süresi içinde
    clock[0] = 61
    got = await source.effective(side.acme)
    assert got["documents"] == WaitPhrase("documents", central["documents"].status_line,    # durum merkezi, cümle kurumun
                                          ("Dosyalara bakıyorum efendim.",))
    assert got["system"] == before["system"]
    assert (await source.effective(side.globex))["documents"] == before["documents"]     # kurum başına


@pytest.fixture(params=["sahte", "postgres"])
async def central_store(request, ops_engine):
    if request.param == "sahte":
        yield FakeCentralWaitPhrases()
        return
    store = PgCentralWaitPhrases(ops_engine)
    before = await store.list()
    yield store
    for p in before:                                                     # paylaşılan veritabanı: göç değerleri
        await store.update(p.kind, p.status_line, p.phrases, p.updated_by)


async def test_central_wait_phrases_admin(central_store):
    svc: CentralWaitPhrasesAdmin = CentralWaitPhrasesService(central_store)
    rows = await svc.list()
    assert [r.kind for r in rows] == list(WAIT_KINDS)
    p = await svc.update("documents", "  Belgelerde arıyor… ", [" Belgelere bakıyorum. "], "ops:ali@hisar.test")
    assert (p.kind, p.status_line, p.phrases, p.updated_by) == ("documents", "Belgelerde arıyor", ("Belgelere bakıyorum.",),
                                                           "ops:ali@hisar.test")
    assert next(r for r in await svc.list() if r.kind == "documents") == p
    p = await svc.update("silence", "yok sayılır", ["Orada mısınız?"], "ops:ali@hisar.test")
    assert p.status_line is None
    for kind, status, phrases in (("documents", "", ["x"]), ("silence", None, []), ("spor", None, ["x"])):
        with pytest.raises(AppError) as e:
            await svc.update(kind, status, phrases, "ops:ali@hisar.test")
        assert e.value.status in (404, 422)
    assert [r.kind for r in await svc.list()] == list(WAIT_KINDS)       # satırlar sabit
