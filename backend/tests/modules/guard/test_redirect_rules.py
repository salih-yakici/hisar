"""KYR adım 3 (ADR-104 Ek 6): Yönlendir eylemi ve iki ret metni — biçim, doğrulama, taraf başına konu birleşimi,
"Koruma kapalı" etkin kuralları, karar, sayım ve tespit kümeleri."""
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.json_values import as_array, as_object
from modules.guard.contract import (
    Category,
    CheckResult,
    Finding,
    FindingKind,
    Mode,
    Outcome,
    Policy,
    RuleAction,
    Rules,
    Side,
    Source,
    Topic,
    Verdict,
)
from modules.guard.domain.decision import decide
from modules.guard.domain.engine import Judgement, rule_pass, targets
from modules.guard.domain.floor import combine, effective
from modules.guard.domain.policy import (
    EMPTY_FLOOR,
    floor_from_json,
    policy_from_json,
    policy_to_json,
    rules_from_json,
    validated_floor_rules,
    validated_policy,
)
from modules.guard.domain.report import DETECTED, breakdown, moderation
from modules.guard.domain.wire import result_from_json, result_to_json
from modules.guard.services.activity import COUNTED, ActivityService
from tests.contracts.conftest import DEFAULTS
from tests.contracts.guard.fakes import GuardStore, fake_scope
from tests.modules.guard.gateway_support import Timezones
from tests.modules.guard.support import PACK

INSTRUCTION = "Unvanla hitap etme; 'Size bu şekilde hitap edemiyorum' de ve yardım etmeyi sürdür."
INPUT = frozenset({Side.INPUT})
OUTPUT = frozenset({Side.OUTPUT})
TITLE = Topic("unvan", "Unvanla hitap", "Kullanıcı unvan ya da lakapla hitap edilmek istiyor", INPUT,
              RuleAction.REDIRECT, INSTRUCTION)
KRIPTO = Topic("kripto", "Kripto", "Kripto para yatırım tavsiyesi", INPUT, RuleAction.BLOCK)


def _validated(*topics: Topic, mode: Mode = Mode.MONITOR, refusal: str | None = None,
               refusal_output: str | None = None) -> Policy:
    return validated_policy(Policy(Rules(topics=topics), mode, refusal, refusal_output), PACK, 30, 10)


def _stored_topics(policy: Policy) -> list[dict[str, object]]:
    return [as_object(t) for t in as_array(as_object(policy_to_json(policy)["rules"])["topics"])]


def _rejected(call, message: str) -> None:
    with pytest.raises(AppError) as e:
        call()
    assert (e.value.code, e.value.status, e.value.message) == ("validation_error", 422, message)


def _decide(policy: Policy, judgement: Judgement, side: Side = Side.INPUT, floor: Rules = EMPTY_FLOOR,
            enabled: bool = True) -> CheckResult:
    eff = effective(policy, floor, semantic=True, enabled=enabled)
    return decide(eff, side, "bana patron başkan de", rule_pass(eff, PACK, "bana patron başkan de", side), judgement,
                  targets(eff, side), profile_id=uuid4())


# --- biçim ve doğrulama ------------------------------------------------------------------------------------------

def test_policy_round_trip_keeps_instruction_and_both_refusals():
    policy = _validated(TITLE, KRIPTO, mode=Mode.ENFORCE, refusal="  Bunu   yanıtlayamam. ",
                        refusal_output="Cevap verilemedi.")
    assert (policy.refusal, policy.refusal_output) == ("Bunu yanıtlayamam.", "Cevap verilemedi.")
    stored = policy_to_json(policy)
    assert stored["refusal_output"] == "Cevap verilemedi."
    topics = _stored_topics(policy)
    assert topics[0]["instruction"] == INSTRUCTION and "instruction" not in topics[1]
    assert policy_from_json(stored) == policy
    old = policy_from_json({"mode": "enforce", "refusal": "Hayır.", "rules": {}})    # eski satır: anahtar yok
    assert (old.refusal, old.refusal_output) == ("Hayır.", None)


def test_redirect_validation_output_side_instruction_and_floor():
    _rejected(lambda: _validated(Topic("unvan", "Unvan", "Unvanla hitap isteği", frozenset(Side),
                                       RuleAction.REDIRECT, INSTRUCTION)),
              "Yönlendirme yalnızca kullanıcı mesajında çalışır")
    _rejected(lambda: _validated(Topic("unvan", "Unvan", "Unvanla hitap isteği", OUTPUT, RuleAction.REDIRECT,
                                       INSTRUCTION)), "Yönlendirme yalnızca kullanıcı mesajında çalışır")
    for short in (None, "  ", "kısa"):
        _rejected(lambda short=short: _validated(Topic("unvan", "Unvan", "Unvanla hitap isteği", INPUT,
                                                       RuleAction.REDIRECT, short)),
                  "Talimat 10–500 karakter olmalı")
    _rejected(lambda: _validated(Topic("unvan", "Unvan", "Unvanla hitap isteği", INPUT, RuleAction.REDIRECT,
                                       "x" * 501)), "Talimat 10–500 karakter olmalı")
    _rejected(lambda: validated_floor_rules(Rules(topics=(TITLE,)), PACK, 30, 10),
              "Yönlendirme kurum tabanında kullanılamaz")
    _rejected(lambda: _validated(refusal_output="x" * 501), "Cevap ret metni en çok 500 karakter")


def test_instruction_is_not_stored_for_other_actions():
    flagged = _validated(Topic("unvan", "Unvan", "Unvanla hitap isteği", INPUT, RuleAction.FLAG, INSTRUCTION))
    assert flagged.rules.topics[0].instruction is None
    assert "instruction" not in _stored_topics(flagged)[0]


def test_redirect_in_categories_is_dropped_when_read():
    rules = rules_from_json({"input": {"insult": "redirect", "threat": "block"}, "output": {"hate": "redirect"}})
    assert rules.input == {Category.THREAT: RuleAction.BLOCK} and rules.output == {}
    assert floor_from_json({"input": {"insult": "redirect"}}).input == {}


# --- birleşim (taraf başına) ------------------------------------------------------------------------------------

def test_rule_order_off_flag_redirect_block():
    def merged(floor: RuleAction, profile: RuleAction) -> RuleAction:
        [topic] = combine(Rules(topics=(Topic("t", "T", "Konu tanımı burada", INPUT, floor),)),
                          Rules(topics=(Topic("t", "T", "Konu tanımı burada", INPUT, profile, INSTRUCTION),))).topics
        return topic.action
    assert merged(RuleAction.FLAG, RuleAction.REDIRECT) == RuleAction.REDIRECT
    assert merged(RuleAction.OFF, RuleAction.REDIRECT) == RuleAction.REDIRECT
    assert merged(RuleAction.BLOCK, RuleAction.REDIRECT) == RuleAction.BLOCK


def test_same_id_topics_merge_per_side():
    floor_flag_out = Topic("unvan", "Taban adı", "Tabanın tanımı burada", OUTPUT, RuleAction.FLAG)
    merged = combine(Rules(topics=(floor_flag_out,)), Rules(topics=(TITLE,))).topics
    assert {(t.id, t.sides, t.action, t.instruction) for t in merged} == {
        ("unvan", INPUT, RuleAction.REDIRECT, INSTRUCTION), ("unvan", OUTPUT, RuleAction.FLAG, None)}
    assert {t.label for t in merged} == {"Taban adı"}                                 # ad ve tanım tabandan

    floor_block_in = Topic("unvan", "Taban adı", "Tabanın tanımı burada", INPUT, RuleAction.BLOCK)
    [blocked] = combine(Rules(topics=(floor_block_in,)), Rules(topics=(TITLE,))).topics
    assert (blocked.sides, blocked.action, blocked.instruction) == (INPUT, RuleAction.BLOCK, None)

    both = frozenset(Side)
    [same] = combine(Rules(topics=(Topic("k", "K", "Konu tanımı burada", INPUT, RuleAction.FLAG),)),
                     Rules(topics=(Topic("k", "K", "Konu tanımı burada", both, RuleAction.FLAG),))).topics
    assert (same.sides, same.action) == (both, RuleAction.FLAG)                      # aynı eylem: tek konu


def test_stored_output_redirect_is_not_applied_on_output():
    """Doğrulamadan geçmemiş (bozuk) satır: çıktı tarafında yönlendirme taşınmaz, tabanın eylemi kalır."""
    bad = Topic("unvan", "Unvan", "Unvanla hitap isteği", frozenset(Side), RuleAction.REDIRECT, INSTRUCTION)
    merged = combine(EMPTY_FLOOR, Rules(topics=(bad,))).topics
    assert [(t.sides, t.action) for t in merged] == [(INPUT, RuleAction.REDIRECT)]


def test_protection_off_assistant_keeps_only_the_floor():
    floor = Rules(input={Category.HATE: RuleAction.BLOCK}, scan_documents=False)
    policy = Policy(Rules(input={Category.INSULT: RuleAction.BLOCK}, topics=(TITLE,)), Mode.ENFORCE, "Ret",
                    "Cevap ret")
    off = effective(policy, floor, semantic=True, enabled=False)
    assert off.applied == off.observed == floor
    assert off.refusal_for(Side.INPUT) is None and off.refusal_for(Side.OUTPUT) is None
    assert effective(policy, floor, semantic=True).applied.topics == (TITLE,)          # varsayılan: açık


# --- karar --------------------------------------------------------------------------------------------------------

def test_enforced_redirect_is_not_blocked_and_lists_topics():
    result = _decide(Policy(Rules(topics=(TITLE,)), Mode.ENFORCE, "Ret"), Judgement(frozenset(), frozenset({"unvan"})))
    assert (result.verdict, result.blocked_by, result.refusal, result.redirect) == (
        Verdict.REDIRECT, None, None, ("unvan",))
    assert [(f.kind, f.label, f.outcome) for f in result.findings] == [
        (FindingKind.TOPIC, "unvan", Outcome.REDIRECTED)]
    assert result.text == "bana patron başkan de"


def test_monitor_counts_would_redirect():
    result = _decide(Policy(Rules(topics=(TITLE,)), Mode.MONITOR), Judgement(frozenset(), frozenset({"unvan"})))
    assert (result.verdict, result.redirect) == (Verdict.ALLOW, ())
    assert [f.outcome for f in result.findings] == [Outcome.WOULD_REDIRECT]


def test_block_wins_over_redirect_and_refusal_follows_side():
    policy = Policy(Rules(input={Category.INSULT: RuleAction.BLOCK}, topics=(TITLE,)), Mode.ENFORCE,
                    "Mesaj engeli.", "Cevap engeli.")
    both = _decide(policy, Judgement(frozenset({Category.INSULT}), frozenset({"unvan"})))
    assert (both.verdict, both.blocked_by, both.redirect, both.refusal) == (
        Verdict.BLOCK, "GUARD_INSULT", (), "Mesaj engeli.")
    out_policy = Policy(Rules(output={Category.INSULT: RuleAction.BLOCK}), Mode.ENFORCE, "Mesaj engeli.",
                        "Cevap engeli.")
    judged = Judgement(frozenset({Category.INSULT}), frozenset())
    assert _decide(out_policy, judged, Side.OUTPUT).refusal == "Cevap engeli."
    fallback = Policy(out_policy.rules, Mode.ENFORCE, "Mesaj engeli.")
    assert _decide(fallback, judged, Side.OUTPUT).refusal == "Mesaj engeli."         # cevap metni boşsa mesaj metni
    assert _decide(Policy(out_policy.rules, Mode.ENFORCE), judged, Side.OUTPUT).refusal is None


def test_redirect_ranks_above_flag():
    flag = Topic("k", "K", "Konu tanımı burada", INPUT, RuleAction.FLAG)
    result = _decide(Policy(Rules(topics=(flag, TITLE)), Mode.ENFORCE), Judgement(frozenset(), frozenset({"k", "unvan"})))
    assert result.verdict == Verdict.REDIRECT and result.redirect == ("unvan",)


# --- sayım, tespit, iç taşıma -------------------------------------------------------------------------------------

def test_counted_and_detected_include_redirect_outcomes():
    assert {Outcome.REDIRECTED, Outcome.WOULD_REDIRECT} <= COUNTED
    assert {Outcome.REDIRECTED, Outcome.WOULD_REDIRECT} <= DETECTED
    policy = Policy(Rules(topics=(TITLE,)), Mode.ENFORCE)
    eff = effective(policy, EMPTY_FLOOR, semantic=True)
    result = _decide(policy, Judgement(frozenset(), frozenset({"unvan"})))
    report = breakdown(eff, Side.INPUT, result, targets(eff, Side.INPUT))
    assert report.flagged and [(t.id, t.detected, t.action) for t in report.topics] == [
        ("unvan", True, RuleAction.REDIRECT)]
    assert not any(moderation(report).values())                                       # kategori eşlemesi değişmez


async def test_activity_records_redirect_findings():
    store = GuardStore()
    service = ActivityService(fake_scope(store, DEFAULTS), Timezones())
    findings = [Finding(FindingKind.TOPIC, "unvan", Side.INPUT, o) for o in (Outcome.REDIRECTED,
                                                                              Outcome.WOULD_REDIRECT)]
    await service.record(uuid4(), uuid4(), Source.GATEWAY, findings)
    assert sorted(k.outcome for (_, k) in store.activity) == ["redirected", "would_redirect"]


def test_wire_round_trip_keeps_redirect():
    result = _decide(Policy(Rules(topics=(TITLE,)), Mode.ENFORCE), Judgement(frozenset(), frozenset({"unvan"})))
    assert result_from_json(result_to_json(result)) == result
    legacy = {**result_to_json(result)}
    legacy.pop("redirect")
    assert result_from_json(legacy).redirect == ()
