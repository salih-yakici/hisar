"""Bekleme ifadeleri (göç 0096): kurallar (durum satırı yalnızca araç türlerinde, cümle sınırları), kurumun ifadesi
alan alan merkezi varsayılanın önüne geçer, kurum ayarı yalnızca owner / admin, önbellek süresi."""
import uuid
from datetime import UTC, datetime

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from modules.studio.adapters.pg_wait_phrases import CachedWaitPhrases
from modules.studio.contract import WAIT_KINDS, CentralWaitPhrase, WaitPhrase
from modules.studio.domain.wait_phrases import clean_phrases, clean_status, merge
from modules.studio.services.wait_phrases import CentralWaitPhrasesService, TenantWaitPhrasesService

T = uuid.uuid4()
CENTRAL = {k: WaitPhrase(k, None if k in ("waiting", "silence", "farewell") else f"{k} durum", (f"{k} cümle",))
           for k in WAIT_KINDS}


def _principal(role):
    return Principal(T, Actor.USER, "kc-1", role)


def test_rules():
    assert clean_status("documents", "  Belgelerde   arıyor… ", required=True) == "Belgelerde arıyor"
    assert clean_status("silence", "yok sayılır", required=True) is None
    with pytest.raises(AppError):
        clean_status("documents", " ", required=True)
    assert clean_status("documents", "", required=False) is None
    assert clean_phrases([" Bir  saniye. ", "Bir saniye.", ""], required=True) == ("Bir saniye.",)
    assert clean_phrases([], required=False) is None
    for bad in ([], ["x" * 121], [str(i) for i in range(11)]):
        with pytest.raises(AppError):
            clean_phrases(bad, required=True)


def test_tenant_phrase_overrides_field_by_field():
    out = merge(CENTRAL, {"documents": (None, ("Dosyalara bakıyorum efendim.",)),
                          "silence": (None, ("Hâlâ orada mısınız?",))})
    assert out["documents"] == WaitPhrase("documents", "documents durum", ("Dosyalara bakıyorum efendim.",))
    assert out["silence"].phrases == ("Hâlâ orada mısınız?",) and out["system"] == CENTRAL["system"]


class Store:
    def __init__(self):
        self.rows: dict = {}
        self.reads = 0

    async def central(self):
        return CENTRAL

    async def own(self, tenant_id):
        self.reads += 1
        return {k: (*v, datetime.now(UTC)) for k, v in self.rows.items()}

    async def save(self, tenant_id, kind, status, phrases, actor):
        self.rows[kind] = (status, phrases)

    async def reset(self, tenant_id, kind, actor):
        self.rows.pop(kind, None)


async def test_tenant_service_saves_resets_and_requires_admin():
    store = Store()
    svc = TenantWaitPhrasesService(store)
    p = await svc.save(_principal(Role.ADMIN), "documents", "", [" Dosyalara bakıyorum. "])
    assert (p.status, p.phrases, p.default_status) == (None, ("Dosyalara bakıyorum.",), "documents durum")
    p = await svc.save(_principal(Role.ADMIN), "documents", None, None)          # ikisi de boş: sıfırlanır
    assert p.phrases is None and "documents" not in store.rows
    await svc.save(_principal(Role.ADMIN), "farewell", "yok sayılır", ["Hoşça kalın."])
    assert store.rows["farewell"] == (None, ("Hoşça kalın.",))
    assert (await svc.reset(_principal(Role.OWNER), "farewell")).phrases is None
    assert [x.kind for x in await svc.list(_principal(Role.MEMBER))] == list(WAIT_KINDS)
    with pytest.raises(AppError):
        await svc.save(_principal(Role.MEMBER), "documents", None, ["x"])
    with pytest.raises(AppError) as e:
        await svc.save(_principal(Role.ADMIN), "spor", None, ["x"])
    assert e.value.status == 404


async def test_central_service_requires_status_for_tool_kinds_and_orders_rows():
    class Central:
        def __init__(self):
            self.saved = []

        async def list(self):
            return [CentralWaitPhrase(k, None, ("x",), "göç", datetime.now(UTC)) for k in reversed(WAIT_KINDS)]

        async def update(self, kind, status, phrases, actor):
            self.saved.append((kind, status, phrases, actor))
            return CentralWaitPhrase(kind, status, phrases, actor, datetime.now(UTC))
    store = Central()
    svc = CentralWaitPhrasesService(store)
    assert [p.kind for p in await svc.list()] == list(WAIT_KINDS)
    await svc.update("documents", "Belgelerde arıyor", ["Bakıyorum."], "ops:ali")
    with pytest.raises(AppError):
        await svc.update("documents", "", ["Bakıyorum."], "ops:ali")
    with pytest.raises(AppError):
        await svc.update("silence", None, [], "ops:ali")
    assert store.saved == [("documents", "Belgelerde arıyor", ("Bakıyorum.",), "ops:ali")]


async def test_cache_reads_once_per_ttl():
    store, now = Store(), [0.0]
    cache = CachedWaitPhrases(store, ttl_s=60, clock=lambda: now[0])
    assert (await cache.effective(T))["documents"] == CENTRAL["documents"]
    store.rows["documents"] = (None, ("Yeni.",))
    assert (await cache.effective(T))["documents"].phrases == ("documents cümle",)
    now[0] = 61
    assert (await cache.effective(T))["documents"].phrases == ("Yeni.",) and store.reads == 2
