"""guard-service iç uçları (KS adım 7): `/internal/check` (yalnızca portal-api; agent-service / runs-worker iç uç
çağırmaz, KS adım 24c) ve HTTP istemcisi (`http_checks`). Kural değerleri ve metin loglanmaz (ADR-019 madde 5). Ayrıca çıktı anlamı (yeni biten
cümle, bağlamla) ve yargıç anahtarının kurumdan istenmesi."""
import logging
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from hisar_core.errors import AppError
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.guard.adapters.http_checks import HttpGuardChecks
from modules.guard.adapters.http_transport import HttpGuardTransport
from modules.guard.adapters.llm_judge import LlmJudge, LlmJudgeModel, load_judge_prompt
from modules.guard.contract import (
    Category,
    GuardServiceUnavailableError,
    Mode,
    Policy,
    ProfileRef,
    RuleAction,
    Rules,
    Side,
    Source,
)
from modules.guard.domain.engine import Judgement
from modules.guard.ports import ModelChange
from tests.contracts.guard.fakes import FakeJudge
from tests.modules.guard.gateway_support import (
    RETIRED_CALLER_TOKEN,
    RULES,
    SECRET,
    TCKN,
    TOKENS,
    litellm_body,
    world,
)

PROMPT = load_judge_prompt(Path(__file__).resolve().parents[4] / "catalog" / "guardrails" / "judge.yaml")


def _svc(caller: str) -> dict[str, str]:
    return {SERVICE_TOKEN_HEADER: TOKENS[caller][0]}


def _transport(w, caller: str) -> HttpGuardTransport:
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=w.app), base_url="http://guard")
    return HttpGuardTransport(client, "http://guard", TOKENS[caller][0], timeout_s=5)


async def test_internal_check_only_for_portal():
    w = world()
    body = {"tenant_id": str(w.acme), "side": "input", "text": "kartal", "source": "try",
            "policy": {"mode": "enforce", "rules": {"custom": [{"kind": "keyword", "label": "Gizli",
                                                                 "value": "kartal", "action": "block"}]}}}
    async with w.client() as c:
        assert (await c.post("/internal/check", json=body)).status_code == 401
        retired = {SERVICE_TOKEN_HEADER: RETIRED_CALLER_TOKEN}          # agent-service'in eski belirteci (24c)
        assert (await c.post("/internal/check", json=body, headers=retired)).status_code == 401
        r = await c.post("/internal/check", json={**body, "source": "api"}, headers=_svc("portal-api"))
        assert r.status_code == 422
        r = await c.post("/internal/check", json=body, headers=_svc("portal-api"))
    assert r.status_code == 200 and (r.json()["verdict"], r.json()["blocked_by"]) == ("block", "word")
    assert w.counted() == []                                                         # Dene sayılmaz


async def test_http_checks_matches_in_process_and_relays_errors(caplog):
    w = world()
    profile = await w.profile(Mode.ENFORCE)
    http = HttpGuardChecks(_transport(w, "portal-api"))
    caplog.set_level(logging.DEBUG)
    for target in (ProfileRef(str(profile)), Policy(RULES, Mode.ENFORCE)):
        over_http = await http.check(w.acme, target, Side.INPUT, f"no {TCKN}", Source.TRY)
        direct = await w.services.checks.check(w.acme, target, Side.INPUT, f"no {TCKN}", Source.TRY)
        assert over_http == direct and over_http.text == "no [TCKN_REDACTED]"
    with pytest.raises(AppError) as e:
        await http.check(w.globex, ProfileRef(str(profile)), Side.INPUT, "x", Source.TRY)
    assert (e.value.code, e.value.status) == ("guard_profile_not_found", 404)
    with pytest.raises(AppError) as e:
        await http.check(w.acme, ProfileRef(), Side.INPUT, "x" * 20001, Source.TRY)
    assert (e.value.code, e.value.status) == ("guard_text_too_long", 422)
    assert TCKN not in caplog.text and "kartal" not in caplog.text


async def test_http_transport_unreachable_is_a_contract_error():
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("yok")
    for answer in (down, lambda request: httpx.Response(500, json={"error": {"code": "internal"}})):
        client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
        http = HttpGuardChecks(HttpGuardTransport(client, "http://guard", "t", timeout_s=1))
        with pytest.raises(GuardServiceUnavailableError):
            await http.check(world().acme, ProfileRef(), Side.INPUT, "x", Source.TRY)


async def test_output_judges_new_sentences_with_context():
    w = world(FakeJudge(Judgement(frozenset({Category.INSULT}), frozenset())))
    await w.profile(Mode.ENFORCE, default=True, rules=Rules(output={Category.INSULT: RuleAction.BLOCK}))
    async with w.client() as c:
        r1 = await c.post("/beta/litellm_basic_guardrail_api", headers={"x-api-key": SECRET},
                          json=litellm_body("response", ["İlk cümle. İkinci"]))
    assert r1.json() == {"action": "BLOCKED", "blocked_reason": "Content blocked: GUARD_INSULT (output)"}
    assert [c["text"] for c in w.judge.calls] == ["İlk cümle."]                      # yarım cümle yargıca gitmez


async def test_judge_key_is_asked_for_the_tenant_and_model():
    asked: list[tuple] = []

    class Chat:
        async def complete_json(self, key, model, system, user, schema, name, metadata):
            asked.append(("chat", key, model))
            return {"categories": {"threat": False}, "topics": {}}

    async def key_for(tenant, model):
        asked.append(("key", tenant, model))
        return "sk-yargic"

    async def latest():
        return ModelChange("qwen4", datetime.now(UTC), "operator")

    judge = LlmJudge(Chat(), key_for, LlmJudgeModel(latest, lambda key: "hisar-qwen4"), PROMPT, 3000)
    w = world(judge)
    await w.profile(Mode.ENFORCE, default=True)
    async with w.client() as c:
        r = await c.post("/beta/litellm_basic_guardrail_api", headers={"x-api-key": SECRET},
                         json=litellm_body("request", ["metin"], stage="semantic"))
    assert r.json() == {"action": "NONE"}
    assert asked == [("key", w.acme, "hisar-qwen4"), ("chat", "sk-yargic", "hisar-qwen4")]
