"""Kurum anahtarı "Korumayı tamamen kapat" (KYR adım 5, ADR-104 Ek 6 madde 5): kapalı kurumda geçitteki bütün aşamalar
`NONE` döner — profil kuralı, kişisel veri maskesi, taban engeli ve yargıç uygulanmaz, Etkinlik'e yazılmaz, gösterge
`outcome="disabled"`; açılınca koruma en geç profil önbelleği süresinde geri gelir (sahte saat). Dene ve dış
`/v1/guard/check` anahtara bakmaz (TL K5); saklama maskesi `tests/contracts/guard/test_readers.py`'de (TL K4)."""
from prometheus_client import REGISTRY

from modules.guard.contract import Category, CustomRule, Mode, ProfileRef, Rules, Side, Source
from modules.guard.domain.engine import Judgement
from modules.guard.services.floor import FloorService
from modules.guard.services.rules import PROFILE_CACHE_S, PolicyLoader
from tests.contracts.conftest import DEFAULTS
from tests.contracts.guard.fakes import FakeJudge, fake_scope
from tests.modules.guard.gateway_support import TCKN, litellm_body, world
from tests.modules.guard.support import PACK

PATH = "/beta/litellm_basic_guardrail_api"
KEY = {"x-api-key": "g" * 32}
FLOOR = Rules(custom=(CustomRule("keyword", "Taban", "şahin", "BLOCK"),), scan_documents=False)


def _threat() -> FakeJudge:
    return FakeJudge(Judgement(frozenset({Category.THREAT}), frozenset()))


def _disabled(stage: str, side: str) -> float:
    labels = {"stage": stage, "side": side, "outcome": "disabled"}
    return REGISTRY.get_sample_value("hisar_guard_checks_total", labels) or 0


async def _post(w, body):
    async with w.client() as c:
        r = await c.post(PATH, json=body, headers=KEY)
    assert r.status_code == 200, r.text
    return r.json()


async def _switched_off(w):
    """Kurallı (TCKN maskesi, `kartal` engeli, tehdit engeli) varsayılan profil + taban engeli, sonra anahtar kapalı."""
    await w.profile(Mode.ENFORCE, default=True)
    floors = FloorService(fake_scope(w.store, DEFAULTS), PACK)
    await floors.save(w.actor(), FLOOR, None)
    await floors.set_protection(w.actor(), off=True, user_id=None)
    return floors


async def test_switched_off_tenant_gets_none_on_every_stage_uncounted_and_unjudged():
    w = world(_threat())
    await _switched_off(w)
    before = {k: _disabled(*k) for k in (("rules", "input"), ("semantic", "input"), ("rules", "output"))}
    for text in (f"kimlik {TCKN}", "kartal geldi", "şahin geldi"):                  # maske, profil ve taban engeli
        assert await _post(w, litellm_body("request", [text])) == {"action": "NONE"}
    assert await _post(w, litellm_body("request", ["seni bulacağım"], stage="semantic")) == {"action": "NONE"}
    for text in (f"numara {TCKN}.", "şahin."):
        assert await _post(w, litellm_body("response", [text], call_id=text)) == {"action": "NONE"}
    await w.services.gateway.drain()
    assert w.counted() == [] and w.judge.calls == [] and w.store.activity == {}
    assert _disabled("rules", "input") == before[("rules", "input")] + 3
    assert _disabled("semantic", "input") == before[("semantic", "input")] + 1
    assert _disabled("rules", "output") == before[("rules", "output")] + 2
    await w.profile(Mode.ENFORCE, default=True, tenant=w.globex)
    other = litellm_body("request", [f"kimlik {TCKN}"], team="team-globex")         # anahtar yalnızca bu kurumun
    assert (await _post(w, other))["action"] == "GUARDRAIL_INTERVENED"


async def test_turning_protection_back_on_applies_within_the_cache_period():
    now = [1000.0]
    w = world()
    floors = await _switched_off(w)
    w.services.gateway.loader = PolicyLoader(fake_scope(w.store, DEFAULTS), PACK, clock=lambda: now[0])
    body = litellm_body("request", ["şahin geldi"])
    assert await _post(w, body) == {"action": "NONE"}
    await floors.set_protection(w.actor(), off=False, user_id=None)
    now[0] += PROFILE_CACHE_S - 1
    assert await _post(w, body) == {"action": "NONE"}                                # önbellek süresi dolmadı
    now[0] += 2
    assert await _post(w, body) == {"action": "BLOCKED", "blocked_reason": "Content blocked: word (input)"}
    assert w.counted() == [("input", "custom", "TABAN", "blocked")]


async def test_try_and_external_check_ignore_the_switch():
    """TL K5: Dene ve dış koruma API'si kapalı kurumda da kuralları uygular ve sonuç döner."""
    w = world()
    await _switched_off(w)
    tried = await w.services.checks.check(w.acme, ProfileRef(), Side.INPUT, "şahin geldi", Source.TRY)
    assert (tried.verdict.value, tried.blocked_by) == ("block", "word")
    async with w.client() as c:
        r = await c.post("/v1/guard/check", json={"input": f"TC {TCKN}"}, headers={"Authorization": "Bearer sk-acme"})
        assert r.status_code == 200 and r.json()["action"] == "mask" and TCKN not in r.json()["masked_text"]
        r = await c.post("/v1/moderations", json={"input": "şahin geldi"}, headers={"Authorization": "Bearer sk-acme"})
    assert r.status_code == 200 and r.json()["results"][0]["flagged"] is True
