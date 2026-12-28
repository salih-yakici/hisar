"""guard alanı (KS): taban birleştirme, izle / uygula, anlamsal anahtar, karar ve sayım; saklanan biçim."""
import pytest

from hisar_core.errors import AppError
from modules.guard.contract import (
    Category,
    CustomRule,
    EntityRule,
    FindingKind,
    Mode,
    Outcome,
    Policy,
    RuleAction,
    Rules,
    Side,
    Topic,
    Verdict,
    evaluate_rules,
)
from modules.guard.domain.decision import countable, decide
from modules.guard.domain.engine import Judgement, enforced_targets, gateway_tool_arguments_pass, rule_pass, targets
from modules.guard.domain.floor import combine, effective, floor_semantic, storage_rules
from modules.guard.domain.policy import (
    EMPTY_FLOOR,
    default_policy,
    floor_from_json,
    policy_from_json,
    policy_to_json,
    validated_floor_rules,
    validated_policy,
    validated_rules,
)
from tests.modules.guard.support import PACK

TCKN = "10000000146"
TOPIC = Topic("kripto", "Kripto", "Kripto para yatırım tavsiyesi", frozenset({Side.INPUT}), RuleAction.BLOCK)
PROFILE = Rules(input={Category.INSULT: RuleAction.FLAG, Category.THREAT: RuleAction.BLOCK},
                entities={"tckn": EntityRule(True, "MASK")},
                custom=(CustomRule("keyword", "Gizli", "kartal", "BLOCK"),), topics=(TOPIC,))
FLOOR = Rules(input={Category.HATE: RuleAction.BLOCK}, entities={"iban": EntityRule(True, "BLOCK")},
              scan_documents=False)


def _decide(policy, text, judgement=None, side=Side.INPUT, floor=FLOOR, semantic=True, unchecked=False):
    eff = effective(policy, floor, semantic=semantic)
    rules = rule_pass(eff, PACK, text, side)
    return decide(eff, side, text, rules, judgement, targets(eff, side), unchecked=unchecked)


def test_floor_is_never_loosened_and_applies_in_monitor_mode():
    merged = combine(FLOOR, Rules(input={Category.HATE: RuleAction.OFF}, entities={"iban": EntityRule(True, "MASK")}))
    assert merged.category(Side.INPUT, Category.HATE) == RuleAction.BLOCK
    assert merged.entities["iban"] == EntityRule(True, "BLOCK")
    monitor = effective(Policy(PROFILE, Mode.MONITOR), FLOOR, semantic=True)
    assert monitor.applied == FLOOR                                                   # izle: yalnızca taban uygulanır
    assert monitor.observed.category(Side.INPUT, Category.THREAT) == RuleAction.BLOCK
    enforce = effective(Policy(PROFILE, Mode.ENFORCE), FLOOR, semantic=True)
    assert enforce.applied == enforce.observed
    assert enforce.applied.category(Side.INPUT, Category.HATE) == RuleAction.BLOCK


def test_custom_rules_union_keeps_stronger_action():
    floor = Rules(custom=(CustomRule("keyword", "A", "Kartal", "MASK"), CustomRule("pattern", "K", "K-##", "BLOCK")))
    merged = combine(floor, Rules(custom=(CustomRule("keyword", "B", "kartal", "BLOCK"),)))
    assert [(c.kind, c.value, c.action) for c in merged.custom] == [("keyword", "Kartal", "BLOCK"),
                                                                    ("pattern", "K-##", "BLOCK")]


def test_semantic_switch_off_keeps_only_floor_categories():
    eff = effective(Policy(PROFILE, Mode.ENFORCE), FLOOR, semantic=False)
    asked = targets(eff, Side.INPUT)
    assert asked.categories == {Category.HATE} and asked.topics == ()
    assert eff.applied.entities["tckn"].enabled                                       # KVKK ve kelime sürer
    assert not targets(effective(Policy(PROFILE, Mode.ENFORCE), EMPTY_FLOOR, semantic=False), Side.INPUT)
    assert floor_semantic(FLOOR) == {Category.HATE}


def test_enforce_masks_blocks_and_sets_gateway_label():
    masked = _decide(Policy(PROFILE, Mode.ENFORCE), f"Kimlik {TCKN}")
    assert masked.verdict == Verdict.MASK and masked.text == "Kimlik [TCKN_REDACTED]"
    assert [(f.kind, f.label, f.outcome) for f in masked.findings] == [(FindingKind.ENTITY, "TCKN", Outcome.MASKED)]
    blocked = _decide(Policy(PROFILE, Mode.ENFORCE, "Bunu yanıtlayamam."), "Kartal projesi")
    assert (blocked.verdict, blocked.blocked_by, blocked.refusal) == (Verdict.BLOCK, "word", "Bunu yanıtlayamam.")
    assert blocked.text == "Kartal projesi"                                           # engel metni değiştirmez


def test_monitor_counts_would_and_applies_nothing_but_floor():
    result = _decide(Policy(PROFILE, Mode.MONITOR), f"Kartal {TCKN}")
    assert result.verdict == Verdict.ALLOW and result.text == f"Kartal {TCKN}"
    assert {(f.label, f.outcome) for f in result.findings} == {("TCKN", Outcome.WOULD_MASK),
                                                               ("GIZLI", Outcome.WOULD_BLOCK)}
    floor_hit = _decide(Policy(PROFILE, Mode.MONITOR), "IBAN TR330006100519786457841326")
    assert floor_hit.verdict == Verdict.BLOCK and floor_hit.blocked_by == "IBAN"     # taban izle kipinde de


def test_semantic_outcomes_and_labels():
    judged = Judgement(frozenset({Category.INSULT, Category.THREAT, Category.SEXUAL}), frozenset({"kripto"}))
    enforce = _decide(Policy(PROFILE, Mode.ENFORCE), "metin", judged)
    assert {(f.kind, f.label, f.outcome) for f in enforce.findings} == {
        (FindingKind.CATEGORY, "insult", Outcome.FLAGGED), (FindingKind.CATEGORY, "threat", Outcome.BLOCKED),
        (FindingKind.TOPIC, "kripto", Outcome.BLOCKED)}                               # sorulmayan kategori sayılmaz
    assert enforce.verdict == Verdict.BLOCK and enforce.blocked_by == "GUARD_THREAT"
    topic_only = _decide(Policy(PROFILE, Mode.ENFORCE), "metin", Judgement(frozenset(), frozenset({"kripto"})))
    assert topic_only.blocked_by == "GUARD_TOPIC"
    monitor = _decide(Policy(PROFILE, Mode.MONITOR), "metin", judged)
    assert monitor.verdict == Verdict.FLAG and {f.outcome for f in monitor.findings} == {Outcome.FLAGGED,
                                                                                         Outcome.WOULD_BLOCK}


def test_unchecked_passes_and_is_reported():
    result = _decide(Policy(PROFILE, Mode.ENFORCE), "metin", unchecked=True)
    assert result.verdict == Verdict.ALLOW and result.unchecked
    assert [(f.label, f.outcome) for f in result.findings] == [("judge", Outcome.UNCHECKED)]


def test_output_side_rules_only_with_scan_output():
    policy = Policy(PROFILE, Mode.ENFORCE)
    assert _decide(policy, TCKN, side=Side.OUTPUT, floor=EMPTY_FLOOR).text == TCKN
    scanned = Policy(Rules(entities=PROFILE.entities, scan_output=True), Mode.ENFORCE)
    assert _decide(scanned, TCKN, side=Side.OUTPUT, floor=EMPTY_FLOOR).text == "[TCKN_REDACTED]"


def test_rule_layer_applies_to_json_argument_text():
    """Kural katmanı JSON argüman metninde de iki tarafta aynı çalışır; geçit bundan yalnızca ENGEL'i kullanır (TL kararı
    F2: argüman maskelenmez, `test_gateway_response_tool_arguments_block_only`)."""
    eff = effective(Policy(Rules(entities=PROFILE.entities, custom=PROFILE.custom, scan_output=True), Mode.ENFORCE),
                    EMPTY_FLOOR, semantic=True)
    args = f'{{"tckn": "{TCKN}"}}'
    for side in Side:
        masked = rule_pass(eff, PACK, args, side)
        assert masked.applied.text == '{"tckn": "[TCKN_REDACTED]"}' and masked.applied.blocked is None
        assert rule_pass(eff, PACK, '{"x": "kartal"}', side).applied.blocked is not None


def test_gateway_response_tool_arguments_block_only():
    """Geçit cevabı: LiteLLM argümanı geri yazamaz — yalnızca ENGEL (metin ve bulgu maskesiz), izle kipinde
    "uygulansaydı: engellenirdi"."""
    rules = Rules(entities=PROFILE.entities, custom=PROFILE.custom, scan_output=True)
    eff = effective(Policy(rules, Mode.ENFORCE), EMPTY_FLOOR, semantic=True)
    args = f'{{"tckn": "{TCKN}"}}'
    masked_only = gateway_tool_arguments_pass(eff, PACK, args)
    assert masked_only.applied.text == args and masked_only.applied.findings == ()
    blocked = gateway_tool_arguments_pass(eff, PACK, f'{{"tckn": "{TCKN}", "x": "kartal"}}')
    assert blocked.applied.blocked is not None and blocked.applied.blocked.block_label == "word"
    monitor = gateway_tool_arguments_pass(effective(Policy(rules, Mode.MONITOR), EMPTY_FLOOR, semantic=True), PACK,
                                          '{"x": "kartal"}')
    assert monitor.applied.blocked is None and monitor.observed.blocked is not None
    result = decide(effective(Policy(rules, Mode.MONITOR), EMPTY_FLOOR, semantic=True), Side.OUTPUT, "x", monitor,
                    None, targets(eff, Side.OUTPUT))
    assert [f.outcome for f in result.findings] == [Outcome.WOULD_BLOCK] and result.blocked_by is None


def test_enforced_targets_empty_in_monitor_mode_unless_floor_requires():
    monitor = effective(Policy(PROFILE, Mode.MONITOR), EMPTY_FLOOR, semantic=True)
    assert targets(monitor, Side.INPUT) and not enforced_targets(monitor, Side.INPUT)
    floored = effective(Policy(PROFILE, Mode.MONITOR), FLOOR, semantic=True)
    assert enforced_targets(floored, Side.INPUT).categories == frozenset({Category.HATE})


def test_only_last_input_message_is_counted():
    """Akışta çağrı başına bir kez sayım geçit testinde (`test_stream_rounds_hold_back_mask_block_and_count_once`,
    atomik küme `StreamStates.first_seen`)."""
    history, last = _decide(Policy(PROFILE, Mode.ENFORCE), f"eski {TCKN}").findings, ()
    assert countable([history, last], Side.INPUT) == ()                               # geçmiş yeniden sayılmaz
    assert countable([history, last], Side.OUTPUT) == history


def test_policy_round_trip_defaults_and_validation():
    policy = Policy(PROFILE, Mode.ENFORCE, "Ret")
    assert policy_from_json(policy_to_json(policy)) == policy
    assert floor_from_json({}) == EMPTY_FLOOR
    default = default_policy(PACK)
    assert default.mode == Mode.MONITOR and default.rules.entities["plaka"] == EntityRule(False, "MASK")
    with pytest.raises(AppError) as e:
        validated_policy(Policy(Rules(topics=(TOPIC, TOPIC))), PACK, 30, 1)
    assert (e.value.code, e.value.status) == ("guard_topic_limit_reached", 409)
    with pytest.raises(AppError) as unknown:
        validated_rules(Rules(entities={"yok": EntityRule(True, "MASK")}), PACK, 30, 10)
    assert "Bilinmeyen" in unknown.value.message
    floor = validated_floor_rules(Rules(entities={"tckn": EntityRule(True, "BLOCK")}), PACK, 30, 10)
    assert set(floor.entities) == {"tckn"}                                            # taban paketi doldurmaz


def test_storage_rules_mask_everything():
    rules = storage_rules(Rules(custom=(CustomRule("keyword", "G", "kartal", "BLOCK"),)), FLOOR, PACK)
    assert all(r == EntityRule(True, "MASK") for r in rules.entities.values())
    assert [c.action for c in rules.custom] == ["MASK"]


def test_rule_order_checksum_then_pattern_then_custom_pattern_then_keyword():
    rules = Rules(entities={"tckn": EntityRule(True, "BLOCK"), "eposta": EntityRule(True, "BLOCK")},
                  custom=(CustomRule("keyword", "Kelime", "kartal", "BLOCK"),
                          CustomRule("pattern", "Kod", "PRJ-####", "BLOCK")))
    policy = Policy(rules, Mode.ENFORCE)
    text = f"kartal PRJ-1234 ali@ornek.com {TCKN}"
    assert _decide(policy, text, floor=EMPTY_FLOOR).blocked_by == "TCKN"            # sağlamalı varlık önce
    assert _decide(policy, text.replace(TCKN, ""), floor=EMPTY_FLOOR).blocked_by == "EPOSTA"
    assert _decide(policy, "kartal PRJ-1234", floor=EMPTY_FLOOR).blocked_by == "KOD"  # kalıp kelimeden önce
    assert _decide(policy, "kartal", floor=EMPTY_FLOOR).blocked_by == "word"


def _words(*rules: tuple[str, str]) -> tuple[CustomRule, ...]:
    return tuple(CustomRule("keyword", f"Kelime {i}", value, action) for i, (value, action) in enumerate(rules))


DOTTED = "i\u0307hale"                 # birleşik noktalı yazım (i + U+0307)


@pytest.mark.parametrize("floor,profile,text", [
    ([("İHALE", "MASK")], [("ihale", "BLOCK")], "ihale iptal"),
    ([("ihale", "MASK")], [("İHALE", "BLOCK")], f"{DOTTED} iptal"),
    ([("İHALE", "MASK")], [(DOTTED, "BLOCK")], f"{DOTTED} iptal"),
    ([], [("İHALE", "MASK"), ("ihale", "BLOCK")], "ihale iptal"),
    ([("İHALE", "MASK"), ("ihale", "BLOCK")], [], "ihale iptal"),
    ([("kırmızı", "MASK")], [("KIRMIZI", "BLOCK")], "kırmızı liste"),
    ([("ihale", "MASK")], [("ihale iptal", "BLOCK")], "ihale iptal"),
], ids=["taban-gizler", "noktali-metin", "noktali-kural", "ayni-profil", "yalniz-taban", "kirmizi", "ortusen"])
def test_block_keyword_wins_over_mask_in_any_order(floor, profile, text):
    """AHD 6b: gizleme metni önce değiştirince engel eşleşecek kelime bulamıyordu. Sıra ve yer (taban / profil) sonucu
    değiştirmez; araç argümanında da engellenir (orada yalnızca engel uygulanır)."""
    for a, b in ((floor, profile), (floor[::-1], profile[::-1]), (profile, floor), (profile[::-1], floor[::-1])):
        eff = effective(Policy(Rules(custom=_words(*b), scan_output=True), Mode.ENFORCE), Rules(custom=_words(*a)),
                        semantic=True)
        for side in Side:
            assert rule_pass(eff, PACK, text, side).applied.blocked_by, (a, b, side)
        arguments = gateway_tool_arguments_pass(eff, PACK, f'{{"konu": "{text}"}}').applied
        assert arguments.blocked is not None and arguments.blocked.block_label == "word", (a, b)


def test_mask_only_keywords_keep_order_and_output():
    """AHD 6b: gizleme kurallarının kendi sırası ve çıktısı aynı; eşleşmeyen engel kuralı metni değiştirmez."""
    masks = _words(("ihale", "MASK"), ("ihale iptal", "MASK"), ("kartal", "MASK"))
    for custom in (masks, (*masks, *_words(("şahin", "BLOCK")))):
        out = _decide(Policy(Rules(custom=custom), Mode.ENFORCE), "ihale iptal, kartal", floor=EMPTY_FLOOR)
        assert out.text == "[KEYWORD_REDACTED] iptal, [KEYWORD_REDACTED]" and out.blocked_by is None
    longer_first = Rules(custom=(masks[1], masks[0]))
    assert _decide(Policy(longer_first, Mode.ENFORCE), "ihale iptal", floor=EMPTY_FLOOR).text == "[KEYWORD_REDACTED]"


def test_storage_mask_keeps_rule_order_when_an_action_is_block():
    """AHD 6b: saklama maskesinde bütün kelimeler gizlenir, kurumun yazdığı sıra ve çıktı aynı kalır."""
    floor, profile = Rules(custom=_words(("ihale", "MASK"))), Rules(custom=_words(("ihale iptal", "BLOCK")))
    out = evaluate_rules(storage_rules(profile, floor, PACK), PACK, "ihale iptal", Side.INPUT)
    assert out.text == "[KEYWORD_REDACTED] iptal" and out.blocked is None


def test_pattern_mask_still_runs_before_keyword_block():
    """AHD 6b sınırı: engel yalnızca kelime kuralları arasında öne geçer."""
    custom = (CustomRule("pattern", "Kod", "PRJ-####", "MASK"), *_words(("PRJ-1234", "BLOCK")))
    out = _decide(Policy(Rules(custom=custom), Mode.ENFORCE), "PRJ-1234", floor=EMPTY_FLOOR)
    assert out.text == "[KOD_REDACTED]" and out.blocked_by is None


def test_argument_text_keys_values_raw_numbers_and_fallback():
    """Cevap argümanı (teslim notu 3, security Y1–D3): anahtar ve değer yaprakları; sayı kaynaktaki biçimiyle (bilimsel
    gösterim dahil); geçersiz ya da çok derin JSON'da ham metin."""
    from modules.guard.domain.messages import argument_text
    assert argument_text('{"a": {"anahtar": ["x", 10000000146, 1.5e3, true, null]}}').split("\n") == \
        ["a", "anahtar", "x", "10000000146", "1.5e3"]
    assert argument_text('{"q": bozuk') == '{"q": bozuk'
    deep = "[" * 100_000 + "1" + "]" * 100_000
    assert argument_text(deep) == deep

