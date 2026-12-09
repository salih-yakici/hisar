"""guard-service iç uçları (KS adım 7): `/internal/check` (yalnızca portal-api), `/internal/rules` (agent-service /
runs-worker; kurum imzalı koruma belirtecinden, imzalayan çağıranın kendi anahtarı) ve HTTP istemcileri
(`http_checks`, `http_rules`). Kural değerleri ve metin loglanmaz (ADR-019 madde 5). Ayrıca çıktı anlamı (yeni biten
cümle, bağlamla) ve yargıç anahtarının kurumdan istenmesi."""
import logging
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from hisar_core.errors import AppError
from hisar_core.headers import GUARD_TOKEN_HEADER
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.guard.adapters.http_checks import HttpGuardChecks
from modules.guard.adapters.http_rules import HttpGuardRules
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
    evaluate_rules,
)
from modules.guard.domain.engine import Judgement
from modules.guard.ports import ModelChange
from tests.contracts.guard.fakes import FakeJudge
from tests.modules.guard.gateway_support import RULES, SECRET, TCKN, TOKENS, guard_tokens, litellm_body, world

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
        assert (await c.post("/internal/check", json=body, headers=_svc("agent-service"))).status_code == 401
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


async def test_internal_rules_reads_tenant_from_the_callers_own_signed_token():
    w = world()
    profile = await w.profile(Mode.ENFORCE)
    claims = {"profile": str(profile), "semantic": True}
    agent = {**_svc("agent-service"), GUARD_TOKEN_HEADER: await guard_tokens().for_tenant(w.acme, claims)}
    async with w.client() as c:
        assert (await c.get("/internal/rules", headers=_svc("agent-service"))).status_code == 401   # belirteç yok
        wrong_signer = {**_svc("runs-worker"), GUARD_TOKEN_HEADER: agent[GUARD_TOKEN_HEADER]}
        assert (await c.get("/internal/rules", headers=wrong_signer)).status_code == 401
        portal = {**_svc("portal-api"), GUARD_TOKEN_HEADER: agent[GUARD_TOKEN_HEADER]}
        assert (await c.get("/internal/rules", headers=portal)).status_code == 401
        ok = await c.get("/internal/rules", headers=agent)
        assert ok.status_code == 200 and (ok.json()["mode"], ok.json()["profile_id"]) == ("enforce", str(profile))
        query = await c.get(f"/internal/rules?profile={uuid4()}&semantic=false", headers=agent)
        assert query.json() == ok.json()                                               # sorgu parametresi okunmaz
        other = {**_svc("agent-service"), GUARD_TOKEN_HEADER: await guard_tokens().for_tenant(w.globex, claims)}
        r = await c.get("/internal/rules", headers=other)
    # başka kurumun profili: o kurumun kuralı dönmez, belirtecin kurumunun varsayılanı (silinmiş profil de böyle)
    assert r.status_code == 200 and r.json()["profile_id"] != str(profile) and r.json()["mode"] == "monitor"


async def test_http_rules_snapshot_cached_and_not_logged(caplog):
    w = world()
    profile = await w.profile(Mode.MONITOR)
    tokens = guard_tokens()
    signed: list[str] = []

    async def token_for(tenant, claims):
        signed.append((str(tenant), dict(claims)))
        return await tokens.for_tenant(tenant, claims)

    rules = HttpGuardRules(_transport(w, "agent-service"), token_for)
    caplog.set_level(logging.DEBUG)
    snap = await rules.rules(w.acme, profile, semantic=False)
    direct = await w.services.rules.rules(w.acme, profile, semantic=False)
    assert (snap.mode, snap.applied, snap.observed, snap.profile_id) == (direct.mode, direct.applied, direct.observed,
                                                                         direct.profile_id)
    assert [(e.slug, e.label, e.pattern, e.checksum, e.default_action) for e in snap.pack.entities] == [
        (e.slug, e.label, e.pattern, e.checksum, e.default_action) for e in direct.pack.entities]   # motorun okuduğu
    assert evaluate_rules(snap.observed, snap.pack, f"no {TCKN}", Side.INPUT).text == "no [TCKN_REDACTED]"
    assert snap.mode == Mode.MONITOR and snap.observed.custom == RULES.custom and snap.applied.custom == ()
    assert snap.observed.input == {} and snap.pack.entity("tckn") is not None       # anlamsal kapalı
    await rules.rules(w.acme, profile, semantic=False)
    assert signed == [(str(w.acme), {"semantic": False, "profile": str(profile)})]   # bir kez; sonra önbellekten
    assert "kartal" not in caplog.text and "Gizli" not in caplog.text


async def test_output_judges_new_sentences_with_context():
    w = world(FakeJudge(Judgement(frozenset({Category.INSULT}), frozenset())))
    await w.profile(Mode.ENFORCE, default=True, rules=Rules(output={Category.INSULT: RuleAction.BLOCK}))
    async with w.client() as c:
        r1 = await c.post("/beta/litellm_basic_guardrail_api", headers={"x-api-key": SECRET},
                          json=litellm_body("response", ["İlk cümle. İkinci"]))
    assert r1.json() == {"action": "BLOCKED", "blocked_reason": "Content blocked: GUARD_INSULT"}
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
