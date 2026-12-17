"""guard-service `POST /internal/mask` (WA, ADR-107; TL kararı 1): web araması sorgusu dışarı gitmeden kurumun saklama
maskesiyle (varsayılan profil ∪ taban, paketteki varlıklar MASKE kipinde) maskelenir.

Teslim notları (kayıt docs/denetim/2026-12-16-wa.md §4): yalnızca agent-service ve runs-worker (başka çağıran 401);
gövde `extra="forbid"`, metin üst sınırı (aşan 422); `guard_activity` ve sayaç yok; logda metin yok; hata olursa
maskesiz metin dönmez (fail-closed)."""
import dataclasses
import logging

import httpx

from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.guard.contract import Mode
from tests.modules.guard.gateway_support import RETIRED_CALLER_TOKEN, TCKN, TOKENS, world

MASK_MAX_CHARS = 400
QUERY = f"müşteri {TCKN} kartal sözleşmesi"


def _svc(caller: str) -> dict[str, str]:
    return {SERVICE_TOKEN_HEADER: TOKENS[caller][0]}


async def test_agent_and_runs_get_the_tenants_mask_without_logging_or_counting(caplog):
    w = world()
    await w.profile(Mode.ENFORCE, default=True)            # kurumun özel kuralı: "kartal" (maske kipinde)
    caplog.set_level(logging.DEBUG)
    async with w.client() as c:
        for caller in ("agent-service", "runs-worker"):
            r = await c.post("/internal/mask", json={"tenant_id": str(w.acme), "text": QUERY}, headers=_svc(caller))
            assert r.status_code == 200, caller
            masked = r.json()["text"]
            assert TCKN not in masked and "[TCKN_REDACTED]" in masked and "kartal" not in masked
            assert masked.startswith("müşteri ") and r.json().keys() == {"text"}
        other = await c.post("/internal/mask", json={"tenant_id": str(w.globex), "text": QUERY},
                             headers=_svc("agent-service"))
    assert TCKN not in other.json()["text"] and "kartal" in other.json()["text"]   # başka kurumun kuralı uygulanmaz
    assert w.counted() == []                                                       # guard_activity yok
    assert TCKN not in caplog.text and "kartal" not in caplog.text and "sözleşmesi" not in caplog.text


async def test_only_agent_service_and_runs_worker_may_call():
    w = world()
    body = {"tenant_id": str(w.acme), "text": QUERY}
    async with w.client() as c:
        assert (await c.post("/internal/mask", json=body)).status_code == 401
        for headers in (_svc("portal-api"), _svc("ops-api"), {SERVICE_TOKEN_HEADER: RETIRED_CALLER_TOKEN}):
            r = await c.post("/internal/mask", json=body, headers=headers)
            assert (r.status_code, r.json()["error"]["code"]) == (401, "not_authenticated")
            assert TCKN not in r.text
        # agent / runs belirteci öteki iç uçları açmaz (Dene yalnızca portal, durum portal + ops)
        for caller in ("agent-service", "runs-worker"):
            check = {"tenant_id": str(w.acme), "side": "input", "text": "x", "source": "try"}
            assert (await c.post("/internal/check", json=check, headers=_svc(caller))).status_code == 401
            assert (await c.get("/internal/status", headers=_svc(caller))).status_code == 401


async def test_body_is_strict_and_bounded():
    w = world()
    async with w.client() as c:
        for body in ({"tenant_id": str(w.acme), "text": QUERY, "profile": "x"},             # extra="forbid"
                     {"tenant_id": str(w.acme), "text": "a" * (MASK_MAX_CHARS + 1)},        # üst sınır
                     {"tenant_id": str(w.acme), "text": ""},
                     {"text": QUERY}):
            r = await c.post("/internal/mask", json=body, headers=_svc("agent-service"))
            assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
            assert TCKN not in r.text                                                       # girdi yansıtılmaz
        r = await c.post("/internal/mask", json={"tenant_id": str(w.acme), "text": "a" * MASK_MAX_CHARS},
                         headers=_svc("runs-worker"))
    assert r.status_code == 200 and len(r.json()["text"]) <= MASK_MAX_CHARS


async def test_masking_failure_never_returns_the_text(caplog):
    """Fail-closed: kurallar okunamazsa 500, gövdede ve logda metin yok; çağıran aramayı yapmaz."""
    class Broken:
        async def masker(self, tenant_id):
            raise RuntimeError("kurallar okunamadı")

    w = world()
    w.app.state.services = dataclasses.replace(w.services, masking=Broken())
    caplog.set_level(logging.DEBUG)
    transport = httpx.ASGITransport(app=w.app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://guard") as c:
        r = await c.post("/internal/mask", json={"tenant_id": str(w.acme), "text": QUERY},
                         headers=_svc("agent-service"))
    assert (r.status_code, r.json()["error"]["code"]) == (500, "internal_error")
    assert TCKN not in r.text and "kartal" not in r.text
    assert TCKN not in caplog.text and "kartal" not in caplog.text
