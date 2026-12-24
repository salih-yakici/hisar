"""guard-service iç uçları (KS adım 7): `/internal/check` (yalnızca portal-api; agent-service / runs-worker iç uç
çağırmaz, KS adım 24c) ve HTTP istemcisi (`http_checks`). Kural değerleri ve metin loglanmaz (ADR-019 madde 5). Ayrıca çıktı anlamı (yeni biten
cümle, bağlamla) ve yargıç anahtarının kurumdan istenmesi.

KPT: portaldan kaynak `try` (sayılmaz) ya da `gateway` (proje talimatı; yalnız profille, Etkinlik'e sayılır); `api`
ve `gateway` + taslak 422; portal dışı çağıran her kaynakta 401; sayılan satırda ve logda metin yok."""
import json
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
    JudgeScope,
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


CALLERS_401 = ({}, {SERVICE_TOKEN_HEADER: RETIRED_CALLER_TOKEN}, _svc("ops-api"), _svc("agent-service"),
               _svc("runs-worker"))


def _sources(w) -> set[tuple]:
    return {(tenant, k.source) for tenant, k in w.store.activity}


async def test_internal_check_callers_by_source():
    """KPT çağıran × kaynak matrisi (security şart 1): portal dışı her çağıran her kaynakta 401; portaldan `try` ve
    kaynaksız (varsayılan `try`) sayılmaz, `gateway` sayılır, `api` 422, `gateway` + taslak 422."""
    w = world()
    await w.profile(Mode.ENFORCE, default=True)
    body = {"tenant_id": str(w.acme), "side": "input", "text": "kartal"}
    draft = {"mode": "enforce", "rules": {"custom": [{"kind": "keyword", "label": "Gizli", "value": "kartal",
                                                      "action": "block"}]}}
    async with w.client() as c:
        for source in ("try", "gateway", "api"):
            for headers in CALLERS_401:
                r = await c.post("/internal/check", json={**body, "source": source}, headers=headers)
                assert r.status_code == 401, (source, headers)
        portal = _svc("portal-api")
        for extra in ({"source": "api"}, {"source": "api", "profile": "Denetim"},
                      {"source": "gateway", "policy": draft}):
            r = await c.post("/internal/check", json={**body, **extra}, headers=portal)
            assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error"), extra
        assert w.counted() == []
        for extra in ({}, {"source": "try"}, {"source": "try", "policy": draft}):
            r = await c.post("/internal/check", json={**body, **extra}, headers=portal)
            assert r.status_code == 200 and r.json()["verdict"] == "block", extra
        assert w.counted() == []                                                     # Dene sayılmaz
        for extra in ({"source": "gateway"}, {"source": "gateway", "profile": "Denetim"}):
            r = await c.post("/internal/check", json={**body, **extra}, headers=portal)
            assert r.status_code == 200 and (r.json()["verdict"], r.json()["blocked_by"]) == ("block", "word")
    assert w.counted() == [("input", "custom", "GIZLI", "blocked")] * 2
    assert _sources(w) == {(w.acme, "gateway")}                                      # yalnız kendi kurumu


async def test_gateway_count_keeps_no_text(caplog):
    """security KPT şart 3: kurala takılan metin (anahtar sözcük, TCKN) `gateway` ile denetlenince sayılan satırda
    yalnızca etiket ve sayı; metin hiçbir log kaydında yok (iç uç ve `HttpGuardChecks` yolu). Başka kurum boş."""
    w = world()
    await w.profile(Mode.MONITOR, default=True)
    text = f"kartal {TCKN}"
    caplog.set_level(logging.DEBUG)
    async with w.client() as c:
        r = await c.post("/internal/check", headers=_svc("portal-api"), json={
            "tenant_id": str(w.acme), "side": "input", "text": text, "source": "gateway"})
    assert r.status_code == 200
    http = HttpGuardChecks(_transport(w, "portal-api"))
    result = await http.check(w.acme, ProfileRef(None), Side.INPUT, text, Source.GATEWAY)
    assert result.text == text                                                       # izle kipi: uygulanmaz
    assert w.counted() == sorted([("input", "custom", "GIZLI", "would_block"),
                                  ("input", "entity", "TCKN", "would_mask")] * 2)
    assert _sources(w) == {(w.acme, "gateway")}
    stored = repr(w.store.activity)
    assert "kartal" not in stored and TCKN not in stored
    assert "kartal" not in caplog.text and TCKN not in caplog.text
    assert all("kartal" not in str(rec.__dict__) and TCKN not in str(rec.__dict__) for rec in caplog.records)


async def test_full_scope_only_with_gateway_and_rejected_by_an_older_service():
    """security §8 şart 1.4: metnin tamamı yalnızca `gateway` ile (`try` ve kaynaksız 422, sayım yok); bilinmeyen
    değer 422. İstemci alanı yalnızca varsayılandan farklıysa yollar: alanı tanımayan eski guard-service
    (`extra="forbid"`) kaydı reddeder, Dene sürer."""
    w = world()
    await w.profile(Mode.ENFORCE, default=True)
    body = {"tenant_id": str(w.acme), "side": "input", "text": "kartal"}
    async with w.client() as c:
        for extra in ({"judge_scope": "full"}, {"judge_scope": "full", "source": "try"},
                      {"judge_scope": "hepsi", "source": "gateway"}):
            r = await c.post("/internal/check", json={**body, **extra}, headers=_svc("portal-api"))
            assert r.status_code == 422, extra
        assert w.counted() == []
        r = await c.post("/internal/check", json={**body, "judge_scope": "full", "source": "gateway"},
                         headers=_svc("portal-api"))
        assert r.status_code == 200 and r.json()["verdict"] == "block"
    sent: list[dict] = []

    def older(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        if "judge_scope" in sent[-1]:
            return httpx.Response(422, json={"error": {"code": "validation_error", "message": "Bilinmeyen alan"}})
        return httpx.Response(200, json={"verdict": "allow", "mode": "enforce", "text": "x", "findings": []})
    client = httpx.AsyncClient(transport=httpx.MockTransport(older))
    http = HttpGuardChecks(HttpGuardTransport(client, "http://guard", "t", timeout_s=1))
    with pytest.raises(AppError) as e:
        await http.check(w.acme, ProfileRef(None), Side.INPUT, "x", Source.GATEWAY, JudgeScope.FULL)
    assert e.value.status == 422 and sent[-1]["judge_scope"] == "full"
    assert (await http.check(w.acme, ProfileRef(None), Side.INPUT, "x", Source.TRY)).text == "x"
    assert "judge_scope" not in sent[-1]
