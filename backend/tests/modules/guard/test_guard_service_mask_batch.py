"""guard-service `POST /internal/mask-batch` (KAY, ADR-112; K5, Ş4): iki çağıran, sınırlı iş, kapalı-hata; en kötü
metinle dolu istek sürerken koruma denetimi en çok 200 ms gecikir; istemci vazgeçince sıradaki metne geçilmez."""
import asyncio
import dataclasses
import logging
import socket
import time

import httpx
import pytest
import uvicorn

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.guard.contract import CustomRule, EntityRule, Excerpt, ExcerptState, Mode, Rules
from modules.guard.services import excerpts
from modules.guard.services.excerpts import ExcerptService
from tests.contracts.conftest import DEFAULTS
from tests.core.pair_samples import WORST
from tests.core.quiet_heap import quiet_heap
from tests.modules.guard.gateway_support import RETIRED_CALLER_TOKEN, TCKN, TOKENS, world

URL = "/internal/mask-batch"


def _svc(caller: str = "agent-service") -> dict[str, str]:
    return {SERVICE_TOKEN_HEADER: TOKENS[caller][0]}


def _body(w, texts, limit=2000, **extra):
    return {"tenant_id": str(w.acme), "limit": limit, "texts": texts, **extra}


async def test_masks_each_text_in_order_without_logging_or_counting(caplog):
    w = world()
    await w.profile(Mode.ENFORCE, default=True)            # kurumun özel kuralı: "kartal"
    caplog.set_level(logging.DEBUG)
    texts = [f"müşteri {TCKN}", "kartal şifre: Kale-1", "", f"uzun metin {TCKN} sonu", "a" * 60]
    async with w.client() as c:
        for caller in ("agent-service", "runs-worker"):
            r = await c.post(URL, json=_body(w, texts, limit=25), headers=_svc(caller))
            assert r.status_code == 200, r.text
            assert r.json() == {"items": [
                {"text": "müşteri [TCKN_REDACTED]", "state": "full"},
                {"text": "[KEYWORD_REDACTED] şifre: ***", "state": "full"}, {"text": "", "state": "full"},
                {"text": "uzun metin [TCKN_REDACTED] ", "state": "cut"}, {"text": "", "state": "dropped"}]}
    assert w.counted() == []
    assert TCKN not in caplog.text and "kartal" not in caplog.text and "Kale-1" not in caplog.text


async def test_only_the_two_callers():
    w = world()
    async with w.client() as c:
        for headers in ({}, _svc("portal-api"), _svc("ops-api"), {SERVICE_TOKEN_HEADER: RETIRED_CALLER_TOKEN}):
            r = await c.post(URL, json=_body(w, [TCKN]), headers=headers)
            assert (r.status_code, r.json()["error"]["code"]) == (401, "not_authenticated")
            assert TCKN not in r.text


async def test_body_is_strict_and_bounded():
    w = world()
    async with w.client() as c:
        for body in (_body(w, [TCKN], profile="x"), _body(w, []), _body(w, [TCKN] * 21), _body(w, ["a" * 2501]),
                     _body(w, [TCKN], limit=0), _body(w, [TCKN], limit=2001), {"limit": 10, "texts": [TCKN]}):
            r = await c.post(URL, json=body, headers=_svc())
            assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
            assert TCKN not in r.text
        assert (await c.post(URL, json=_body(w, ["a b" * 833] * 20), headers=_svc())).status_code == 200


async def test_failure_returns_no_text(caplog):
    class Broken:
        async def excerpter(self, tenant_id):
            raise RuntimeError("kurallar okunamadı")

    w = world()
    w.app.state.services = dataclasses.replace(w.services, excerpts=ExcerptService(Broken()))
    caplog.set_level(logging.DEBUG)
    transport = httpx.ASGITransport(app=w.app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://guard") as c:
        r = await c.post(URL, json=_body(w, [TCKN]), headers=_svc())
    assert (r.status_code, r.json()["error"]["code"]) == (500, "internal_error")
    assert TCKN not in r.text and TCKN not in caplog.text


class Counting:
    """Kaç metin işlendiğini ve aynı anda kaç isteğin içeride olduğunu sayar."""

    def __init__(self) -> None:
        self.done = self.inside = self.peak = 0

    async def excerpter(self, tenant_id):
        self.inside += 1
        self.peak = max(self.peak, self.inside)
        await asyncio.sleep(0.01)
        self.inside -= 1

        def one(text: str, limit: int) -> Excerpt:
            self.done += 1
            return Excerpt(text, ExcerptState.FULL)
        return one


async def test_one_batch_at_a_time_and_time_limit(monkeypatch):
    counting = Counting()
    svc, tenant = ExcerptService(counting), world().acme
    await asyncio.gather(*(svc.mask(tenant, ["a", "b"], 10, lambda: False) for _ in range(4)))
    assert (counting.peak, counting.done) == (1, 8)
    monkeypatch.setattr(excerpts, "BATCH_TIMEOUT_S", 0.05)
    with pytest.raises(AppError) as e:
        await svc.mask(tenant, ["a"] * 20, 10, lambda: False)
    assert (e.value.code, e.value.status) == ("internal_error", 500)
    assert counting.done < 8 + 20
    monkeypatch.setattr(excerpts, "BATCH_TIMEOUT_S", 5.0)
    assert len(await svc.mask(tenant, ["a"], 10, lambda: False)) == 1          # kilit bırakılmış


async def _serve(app) -> tuple[uvicorn.Server, asyncio.Task, str]:
    listener = socket.create_server(("127.0.0.1", 0))        # bağlantılar sunucu açılana dek kuyrukta bekler
    server = uvicorn.Server(uvicorn.Config(app, log_config=None, lifespan="off"))
    task = asyncio.create_task(server.serve(sockets=[listener]))
    return server, task, f"http://127.0.0.1:{listener.getsockname()[1]}"


async def test_abandoned_client_stops_the_work():
    """Gerçek sunucu ve bağlantı: istemcinin süresi dolunca kalan metinler işlenmez (Ş4)."""
    w, counting = world(), Counting()
    w.app.state.services = dataclasses.replace(w.services, excerpts=ExcerptService(counting))
    server, task, url = await _serve(w.app)
    try:
        async with httpx.AsyncClient(base_url=url, timeout=0.15) as c:
            with pytest.raises(httpx.ReadTimeout):
                await c.post(URL, json=_body(w, ["a"] * 20), headers=_svc())
        await asyncio.sleep(0.6)
    finally:
        server.should_exit = True
        await task
    assert 0 < counting.done < 15


@pytest.mark.parametrize("seed", ["1", *WORST])
async def test_worst_batch_delays_a_check_at_most_200_ms(seed):
    """K5 eşiği: en çok sayıda özel kural, en kötü metin (bitişik rakam, ad / değer çifti), yargıçsız denetim. Test sürecinin yığını
    (kaynak ağaçları) ölçüm dışıdır: onun tam çöp toplaması tek başına 200 ms sürüyor, serviste yok."""
    most = DEFAULTS[Limit.GUARDRAIL_RULES_PER_TENANT]
    rules = Rules(entities={"tckn": EntityRule(True, "MASK")}, custom=tuple(
        CustomRule("keyword", f"K{i}", f"gizli proje {i}", "MASK") for i in range(most)))
    w = world()
    await w.profile(Mode.ENFORCE, default=True, rules=rules)
    server, task, url = await _serve(w.app)
    check = {"tenant_id": str(w.acme), "side": "input", "text": f"müşteri {TCKN}", "source": "try"}

    async def one(c: httpx.AsyncClient) -> float:
        started = time.perf_counter()
        assert (await c.post("/internal/check", json=check, headers=_svc("portal-api"))).status_code == 200
        return time.perf_counter() - started
    try:
        with quiet_heap():
            async with httpx.AsyncClient(base_url=url, timeout=10) as c:
                idle = sorted([await one(c) for _ in range(20)])[10]
                batch = asyncio.create_task(c.post(URL, json=_body(w, [('{"value":1,' * (seed != "1") + seed * 2500)[:2500]] * 20), headers=_svc()))
                busy = []
                while not batch.done():
                    busy.append(await one(c))
                assert batch.result().status_code == 200
    finally:
        server.should_exit = True
        await task
    assert w.judge.calls == [] and len(busy) > 5
    assert max(busy) - idle <= 0.2, (idle, max(busy))
