"""Koruma durumu (KS adım 11, K3): guard-service `GET /internal/status` (yalnızca portal-api ve ops-api), yargıcın son
alarm nedenli hatası (Redis `guard:judge:last_error`; zaman ve neden, metin yok) ve HTTP istemcisi (ulaşılamazsa
`UNREACHABLE`)."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest

from hisar_core.errors import AppError
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.guard.adapters.http_status import HttpGuardStatus
from modules.guard.adapters.http_transport import HttpGuardTransport
from modules.guard.adapters.llm_judge import LlmJudge, LlmJudgeModel
from modules.guard.adapters.redis_judge_health import KEY, RedisJudgeHealth
from modules.guard.contract import JUDGE_ERROR_WINDOW_S, UNREACHABLE, Category, JudgeError, Side
from modules.guard.ports import JudgeUnavailableError
from modules.guard.services.status import ServiceStatusReporter
from tests.modules.guard.gateway_support import RETIRED_CALLER_TOKEN, TOKENS, world
from tests.modules.guard.test_llm_judge import PROMPT, Changes, Chat, key_for


def _svc(caller: str) -> dict[str, str]:
    return {SERVICE_TOKEN_HEADER: TOKENS[caller][0]}


async def test_status_endpoint_callers_and_judge_health():
    w = world()
    async with w.client() as c:
        for caller in ("portal-api", "ops-api"):
            r = await c.get("/internal/status", headers=_svc(caller))
            assert r.json() == {"judge_model": "hisar-qwen", "judge_healthy": True, "judge_error": None}
        assert (await c.get("/internal/status", headers={SERVICE_TOKEN_HEADER: RETIRED_CALLER_TOKEN})).status_code == 401
        assert (await c.get("/internal/status")).status_code == 401
        await w.services.status._health.failed("timeout")
        body = (await c.get("/internal/status", headers=_svc("ops-api"))).json()
    assert body["judge_healthy"] is False and body["judge_error"]["reason"] == "timeout"


async def test_off_model_is_not_healthy_and_old_error_is_forgotten():
    class Health:
        def __init__(self, error):
            self.error = error

        async def last(self):
            return self.error
    now = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)

    async def model():
        return "hisar-qwen"

    async def off():
        return None
    old = JudgeError(now - timedelta(seconds=JUDGE_ERROR_WINDOW_S + 1), "unavailable")
    fresh = JudgeError(now - timedelta(seconds=10), "unavailable")
    assert (await ServiceStatusReporter(model, Health(old), lambda: now).status()).judge_healthy is True
    assert (await ServiceStatusReporter(model, Health(fresh), lambda: now).status()).judge_healthy is False
    status = await ServiceStatusReporter(off, Health(None), lambda: now).status()
    assert (status.reachable, status.judge_model, status.judge_healthy) == (True, None, False)


@pytest.mark.parametrize(("error", "reason"), [(AppError("gateway_unavailable", 502), "unavailable"),
                                               (AppError("budget_exceeded", 429), "budget")])
async def test_judge_reports_failures_to_health(error, reason):
    seen = []

    async def failed(r):
        seen.append(r)
    changes = Changes("qwen4")
    judge = LlmJudge(Chat(error=error), key_for, LlmJudgeModel(changes.latest, {"qwen4": "hisar-qwen4"}.get), PROMPT,
                     3000, failed=failed)
    with pytest.raises(JudgeUnavailableError):
        await judge.judge(uuid4(), Side.INPUT, "metin", "", frozenset({Category.THREAT}), ())
    assert seen == [reason]


async def test_redis_health_keeps_only_alarm_reasons(redis):
    await redis.delete(KEY)
    health = RedisJudgeHealth(redis, lambda: datetime(2026, 12, 9, 12, 0, tzinfo=UTC))
    for reason in ("budget", "denied", "disabled"):
        await health.failed(reason)
    assert await health.last() is None
    await health.failed("timeout")
    assert await health.last() == JudgeError(datetime(2026, 12, 9, 12, 0, tzinfo=UTC), "timeout")
    await redis.set(KEY, "bozuk")
    assert await health.last() is None
    await redis.delete(KEY)


async def test_http_status_round_trip_and_unreachable():
    w = world(model=None)
    async with w.client() as c:
        ok = await HttpGuardStatus(HttpGuardTransport(c, "http://guard", TOKENS["portal-api"][0], timeout_s=5)).status()
    assert (ok.reachable, ok.judge_model, ok.judge_healthy) == (True, None, False)

    def down(request):
        raise httpx.ConnectError("yok")

    def broken(request):
        return httpx.Response(200, json={"judge_error": {"at": "dün"}})

    for handler in (down, broken, lambda r: httpx.Response(500)):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            status = await HttpGuardStatus(HttpGuardTransport(c, "http://guard", "t", timeout_s=5)).status()
        assert status == UNREACHABLE


async def test_health_write_failure_is_logged_and_the_judge_error_survives(caplog):
    """D2: sağlık kaydı (Redis) yazılamazsa `exc_info` ile loglanır, asıl `JudgeUnavailableError` yükselir."""
    async def broken(reason):
        raise ConnectionError("redis yok")
    changes = Changes("qwen4")
    judge = LlmJudge(Chat(error=AppError("gateway_unavailable", 502)), key_for,
                     LlmJudgeModel(changes.latest, {"qwen4": "hisar-qwen4"}.get), PROMPT, 3000, failed=broken)
    with pytest.raises(JudgeUnavailableError) as e:
        await judge.judge(uuid4(), Side.INPUT, "metin", "", frozenset({Category.THREAT}), ())
    assert e.value.reason == "unavailable"
    record = next(r for r in caplog.records if r.message == "guard.health_unrecorded")
    assert record.exc_info is not None and "metin" not in caplog.text
