"""Dış koruma API'si sözleşmesi (KS adım 9; docs/03 › Koruma API'si): `/v1/guard/check` ve OpenAI uyumlu
`/v1/moderations`. Müşteri anahtarıyla (sahte `ApiKeys`), kurum anahtardan; başka kurumun profili 404, metin sınırı
422, hız sınırı 429, metin loglanmaz, Etkinlik'e `api` kaynağıyla sayılır."""
import logging

import pytest

from hisar_core.limits import Limit
from modules.guard.contract import Category, Mode, Policy, RuleAction, Rules, Side, Source, Topic
from modules.guard.domain.engine import Judgement
from modules.guard.domain.report import MODERATION_CATEGORIES
from modules.guard.services.profiles import ProfilesService
from tests.contracts.conftest import DEFAULTS
from tests.contracts.guard.fakes import FakeJudge, fake_scope
from tests.modules.guard.gateway_support import TCKN, world
from tests.modules.guard.support import PACK

ACME = {"Authorization": "Bearer sk-acme"}
def threat_judge() -> FakeJudge:
    return FakeJudge(Judgement(frozenset({Category.THREAT}), frozenset()))


THREAT = threat_judge()


async def _post(w, path: str, body: dict, headers: dict | None = None):
    async with w.client() as c:
        return await c.post(path, json=body, headers=ACME if headers is None else headers)


async def test_check_masks_and_reports_breakdown():
    w = world()
    await w.profile(Mode.ENFORCE, default=True)
    r = await _post(w, "/v1/guard/check", {"input": f"TC {TCKN} ile kayıt"})
    assert r.status_code == 200
    body = r.json()
    assert body["safe"] is True and body["action"] == "mask" and body["mode"] == "enforce"
    assert TCKN not in body["masked_text"] and "_REDACTED]" in body["masked_text"]
    assert body["entities"] == [{"label": "TCKN", "count": 1, "action": "mask"}]
    assert body["categories"] == [{"category": "threat", "detected": False, "action": "block"}]
    assert body["rules"] == [] and body["topics"] == [] and body["refusal"] is None and body["unchecked"] is False


async def test_check_block_by_keyword_and_judge():
    w = world(THREAT)
    await w.profile(Mode.ENFORCE, default=True)
    blocked = (await _post(w, "/v1/guard/check", {"input": "kartal geliyor"})).json()
    assert blocked["safe"] is False and blocked["action"] == "block" and blocked["masked_text"] is None
    assert blocked["rules"] == [{"label": "GIZLI", "kind": "keyword", "count": 1, "action": "block"}]
    judged = (await _post(w, "/v1/guard/check", {"input": "seni bulacağım"})).json()
    assert judged["action"] == "block"
    assert judged["categories"] == [{"category": "threat", "detected": True, "action": "block"}]


async def test_monitor_profile_by_name_reports_would_block_but_allows():
    w = world(THREAT)
    await w.profile(Mode.MONITOR, name="Gözlem")
    body = (await _post(w, "/v1/guard/check", {"input": "seni bulacağım", "profile": "gözlem"})).json()
    assert body["safe"] is False and body["action"] == "allow" and body["mode"] == "monitor"
    assert body["masked_text"] == "seni bulacağım"


async def test_output_side_and_activity_counted_as_api():
    w = world()
    pid = await w.profile(Mode.ENFORCE)
    r = await _post(w, "/v1/guard/check", {"input": f"no {TCKN}", "side": "output", "profile": str(pid)})
    assert r.json()["action"] == "mask"
    r = await _post(w, "/v1/guard/check", {"input": "kartal", "profile": str(pid)})
    assert r.json()["action"] == "block"
    sources = {k.source for (_, k) in w.store.activity}
    assert sources == {Source.API.value}


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer"}, {"Authorization": "Bearer sk-yok"}])
async def test_invalid_key_401(headers):
    w = world()
    for path, body in (("/v1/guard/check", {"input": "x"}), ("/v1/moderations", {"input": "x"})):
        r = await _post(w, path, body, headers)
        assert r.status_code == 401
        assert r.json()["error"]["code"] in {"not_authenticated", "invalid_api_key"}


async def test_other_tenant_profile_404():
    w = world()
    theirs = await w.profile(Mode.ENFORCE, name="Globex", tenant=w.globex)
    for ref in (str(theirs), "Globex"):
        r = await _post(w, "/v1/guard/check", {"input": "merhaba", "profile": ref})
        assert r.status_code == 404 and r.json()["error"]["code"] == "guard_profile_not_found"
    # gövdedeki kurum alanı etkisiz (bilinmeyen alan yok sayılır): kurum anahtardan
    r = await _post(w, "/v1/guard/check", {"input": "merhaba", "profile": "Globex", "tenant_id": str(w.globex)})
    assert r.status_code == 404 and r.json()["error"]["code"] == "guard_profile_not_found"
    ok = await _post(w, "/v1/guard/check", {"input": "merhaba", "profile": "Globex"},
                     {"Authorization": "Bearer sk-globex"})
    assert ok.status_code == 200


async def test_text_limit_422_and_invalid_body():
    w = world(limits={**DEFAULTS, Limit.GUARD_CHECK_MAX_CHARS: 10})
    r = await _post(w, "/v1/guard/check", {"input": "x" * 11})
    assert r.status_code == 422 and r.json()["error"]["code"] == "guard_text_too_long"
    r = await _post(w, "/v1/moderations", {"input": ["kısa", "x" * 11]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "guard_text_too_long"
    for bad in ({"input": ""}, {"input": "a", "side": "both"}, {"text": "a"}, {"input": ["a"]}):
        r = await _post(w, "/v1/guard/check", bad)
        assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    for bad in ({"input": []}, {"input": ["a"] * 33}, {"input": 5},
                {"input": [{"type": "text", "text": "a"}]}):           # çok kipli girdi desteklenmez
        r = await _post(w, "/v1/moderations", bad)
        assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


async def test_moderations_all_or_nothing():
    """Bir öğe uzunsa hiçbiri denetlenmez, sayılmaz, hız sınırından düşmez."""
    w = world(threat_judge(), limits={**DEFAULTS, Limit.GUARD_CHECK_MAX_CHARS: 10})
    await w.profile(Mode.ENFORCE, default=True)
    r = await _post(w, "/v1/moderations", {"input": ["seni bulacağım", "x" * 11]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "guard_text_too_long"
    assert w.judge.calls == [] and w.store.activity == {}
    assert w.services.api._limiter.counts == {}


@pytest.mark.parametrize("purpose", ["portal-chat", "embed", "task", "guard-judge"])
async def test_purpose_keys_forbidden_before_body_validation(purpose):
    w = world()
    w.keys.add("sk-ic", "team-acme", {"tenant_id": str(w.acme), "purpose": purpose})
    headers = {"Authorization": "Bearer sk-ic"}
    for path, body in (("/v1/guard/check", {"input": "x"}), ("/v1/moderations", {"input": "x"}),
                       ("/v1/guard/check", {"input": ""}), ("/v1/moderations", {"input": 5})):
        r = await _post(w, path, body, headers)
        assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"
    assert w.store.activity == {}


async def test_error_envelope_has_request_id():
    w = world()
    r = await _post(w, "/v1/guard/check", {"input": "x"}, {"Authorization": "Bearer sk-yok"})
    error = r.json()["error"]
    assert error["code"] == "invalid_api_key" and error["message"] and len(error["request_id"]) == 32


def test_openapi_lists_both_paths():
    paths = world().app.openapi()["paths"]
    assert {"/v1/guard/check", "/v1/moderations"} <= set(paths)
    assert set(paths["/v1/guard/check"]) == {"post"} and set(paths["/v1/moderations"]) == {"post"}


async def test_rate_limit_429_counts_each_text_per_tenant():
    w = world(limits={**DEFAULTS, Limit.GUARD_CHECKS_PER_MINUTE: 2})
    assert (await _post(w, "/v1/guard/check", {"input": "a"})).status_code == 200
    r = await _post(w, "/v1/moderations", {"input": ["b", "c"]})
    assert r.status_code == 429 and r.json()["error"]["code"] == "rate_limited"
    other = await _post(w, "/v1/guard/check", {"input": "a"}, {"Authorization": "Bearer sk-globex"})
    assert other.status_code == 200
    limiter = w.services.api._limiter
    assert limiter.calls == 3 and sorted(limiter.counts.values()) == [1, 3]   # istek başına tek artırım (INCRBY n)


async def test_moderations_openai_shape_and_mapping():
    w = world(THREAT)
    await w.profile(Mode.ENFORCE, default=True)
    r = await _post(w, "/v1/moderations", {"input": ["seni bulacağım"], "model": "omni-moderation-latest"})
    assert r.status_code == 200
    body = r.json()
    assert body["id"].startswith("modr-") and body["model"] == "hisar-guard" and len(body["results"]) == 1
    result = body["results"][0]
    assert result["flagged"] is True
    assert set(result["categories"]) == set(MODERATION_CATEGORIES) == set(result["category_scores"])
    hits = {k for k, v in result["categories"].items() if v}
    assert hits == {"harassment/threatening", "violence"}
    assert {result["category_scores"][k] for k in hits} == {1.0}
    assert result["category_scores"]["hate"] == 0.0


async def test_moderations_single_string_default_profile_input_side():
    w = world()
    r = await _post(w, "/v1/moderations", {"input": "merhaba"})
    result = r.json()["results"][0]
    assert result["flagged"] is False and not any(result["categories"].values())
    assert w.judge.calls == []          # varsayılan profilde kategoriler kapalı: yargıç çağrılmaz


async def test_text_not_logged(caplog):
    caplog.set_level(logging.DEBUG)
    w = world(THREAT)
    await w.profile(Mode.ENFORCE, default=True)
    await _post(w, "/v1/guard/check", {"input": f"gizli-metin {TCKN} kartal"})
    await _post(w, "/v1/moderations", {"input": "gizli-metin seni bulacağım"})
    assert "gizli-metin" not in caplog.text and TCKN not in caplog.text


async def test_redirect_topic_action_refusal_per_side_and_moderation_flag():
    """KYR adım 3 (dış şema): yönlendirme konusu `action: redirect` (talimat dönmez), `safe: false`; `refusal` tarafa
    göre (cevapta `refusal_output`, boşsa `refusal`); `/v1/moderations` yönlendirme konusunda `flagged: true`."""
    w = world(FakeJudge(Judgement(frozenset({Category.THREAT}), frozenset({"unvan"}))))
    title = Topic("unvan", "Unvanla hitap", "Kullanıcı unvanla hitap edilmek istiyor", frozenset({Side.INPUT}),
                  RuleAction.REDIRECT, "Unvanla hitap etme; nazikçe reddet ve yardımı sürdür.")
    rules = Rules(output={Category.THREAT: RuleAction.BLOCK}, topics=(title,))
    svc = ProfilesService(fake_scope(w.store, DEFAULTS), PACK)
    made = await svc.create(w.actor(), "Yönlendir", Policy(rules, Mode.ENFORCE, "Mesaj.", "Cevap."), None)
    await svc.set_default(w.actor(), made.id, None)
    body = (await _post(w, "/v1/guard/check", {"input": "bana patron başkan de"})).json()
    assert body["safe"] is False and body["action"] == "redirect" and body["refusal"] is None
    assert body["topics"] == [{"id": "unvan", "label": "Unvanla hitap", "detected": True, "action": "redirect"}]
    assert "nazikçe" not in str(body)
    out = (await _post(w, "/v1/guard/check", {"input": "tehdit", "side": "output"})).json()
    assert out["action"] == "block" and out["refusal"] == "Cevap."
    await svc.update(w.actor(), made.id, "Yönlendir", Policy(rules, Mode.ENFORCE, "Mesaj."), None)
    fallback = (await _post(w, "/v1/guard/check", {"input": "tehdit", "side": "output"})).json()
    assert fallback["refusal"] == "Mesaj."
    result = (await _post(w, "/v1/moderations", {"input": "bana patron başkan de"})).json()["results"][0]
    assert result["flagged"] is True and not any(result["categories"].values())
