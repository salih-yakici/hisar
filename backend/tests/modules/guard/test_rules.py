"""guard kural katmanı (KS; ADR-019 kuralları): KVKK paketi örnekleri, kalıp → desen, özel kural doğrulaması, sağlama,
kısıtlar. KS adım 21'de eski platform alan testinden (`tests/modules/platform/test_guardrails_domain.py`, eski önizleme
silindi) yaşayan koda taşındı: aynı girdi, aynı beklenen çıktı, yeni motor (`evaluate_rules`, `validated_rules`)."""
import re
import time

import pytest

from hisar_core.errors import AppError
from modules.guard.contract import (
    CustomRule,
    EntityRule,
    Rules,
    Side,
    clean_rule,
    evaluate_rules,
    iban_valid,
    pattern_name,
    rule_spans,
    tckn_valid,
    template_regex,
)
from modules.guard.domain.policy import validated_rules
from tests.modules.guard.support import PACK


def _only(slug: str, action="MASK") -> Rules:
    return Rules(entities={e.slug: EntityRule(e.slug == slug, action) for e in PACK.entities})


def _apply(rules: Rules, text: str):
    return evaluate_rules(rules, PACK, text, Side.INPUT)


@pytest.mark.parametrize("entity", PACK.entities, ids=lambda e: e.slug)
def test_pack_examples(entity):
    assert entity.examples_match and entity.examples_no_match, "her desenin iki yönlü örneği olmalı"
    rules = _only(entity.slug)
    for text in entity.examples_match:
        out = _apply(rules, text)
        assert out.findings and f"[{entity.label}_REDACTED]" in out.text, (entity.slug, text, out.text)
    for text in entity.examples_no_match:
        assert _apply(rules, text).text == text, (entity.slug, text)


def test_pack_defaults_mask_mixed_text_and_off_entities_stay():
    rules = Rules(entities={e.slug: EntityRule(e.default_enabled, e.default_action) for e in PACK.entities})
    text = ("Ayşe'nin TCKN'si 10000000146, IBAN TR33 0006 1005 1978 6457 8413 26, tel 0532 123 45 67, "
            "e-posta ayse@ornek.com.tr, aracı 34 ABC 123.")
    out = _apply(rules, text)
    assert out.text == ("Ayşe'nin TCKN'si [TCKN_REDACTED], IBAN [IBAN_REDACTED], tel [TELEFON_REDACTED], "
                        "e-posta [EPOSTA_REDACTED], aracı 34 ABC 123.")
    assert {f.label for f in out.findings} == {"TCKN", "IBAN", "TELEFON", "EPOSTA"}   # plaka varsayılan kapalı


def test_block_returns_rule_and_keeps_text():
    out = _apply(_only("tckn", "BLOCK"), "No: 10000000146")
    assert out.blocked_by == "TCKN" and out.text == "No: 10000000146"


def test_custom_keyword_and_template():
    rules = Rules(custom=(clean_rule(CustomRule("keyword", "Proje", "Proje Kartal", "MASK")),
                          clean_rule(CustomRule("pattern", "Proje kodu", "PRJ-####", "MASK"))))
    out = _apply(rules, "proje kartal PRJ-2024 ve PRJ-20245, XPRJ-2024")
    assert out.text == "[KEYWORD_REDACTED] [PROJE_KODU_REDACTED] ve PRJ-20245, XPRJ-2024"


def _word(value: str) -> Rules:
    return Rules(custom=(clean_rule(CustomRule("keyword", "Kelime", value, "MASK")),))


@pytest.mark.parametrize("written", ["İHALE", "ihale", "İhale", "IHALE", "I\u0307HALE", "i\u0307hale"])
def test_keyword_with_dotted_capital_i_matches_every_spelling(written):
    """AHD: "İ" küçültülünce iki karaktere ayrılıyor, "İHALE" kuralı olağan yazımları yakalamıyordu. Birleşik noktalı
    yazım da (I / i + U+0307) yakalanır; maske ve kesim aralığı tam sözcüğü kapsar."""
    text = f"Yarınki {written} iptal"
    assert _apply(_word("İHALE"), text).text == "Yarınki [KEYWORD_REDACTED] iptal"
    assert rule_spans(_word("İHALE"), PACK, text) == ((8, 8 + len(written)),)


def test_keyword_without_dotted_capital_i_is_unchanged():
    for value, hits, misses in (("KIRMIZI", ("KIRMIZI", "kırmızı", "kirmizi"), ("KRMZ",)),
                                ("IĞDIR", ("IĞDIR", "Iğdır", "ığdır", "iğdir"), ("IGDIR",))):
        for text in hits:
            assert _apply(_word(value), text).text == "[KEYWORD_REDACTED]", (value, text)
        for text in misses:
            assert _apply(_word(value), text).text == text, (value, text)


def test_keyword_with_dotted_capital_i_stays_escaped():
    assert _apply(_word("a.İ+"), "A.i+ abi a.ii").text == "[KEYWORD_REDACTED] abi a.ii"


def test_template_regex_is_bounded_and_linear():
    rx = re.compile(template_regex("SN-??-###"), re.IGNORECASE)
    assert rx.search("seri SN-AB-123 yazılı") and not rx.search("SN-AB-1234") and not rx.search("SN-A1-123")
    assert rx.search("sn-çğ-001")                                                   # Türkçe harf, harf duyarsız
    started = time.perf_counter()
    re.compile(template_regex("#" * 40), re.IGNORECASE).search("1" * 39 + "x" + "1" * 50_000)
    assert time.perf_counter() - started < 0.5                                       # ReDoS yok
    assert template_regex("a.b*c") == r"(?<!\w)a\.b\*c(?!\w)"                         # meta karakter kaçışlı


def test_pattern_name():
    assert pattern_name("Proje kodu") == "PROJE_KODU"
    assert pattern_name("Müşteri İD") == "MUSTERI_ID"
    assert pattern_name("--") == ""


@pytest.mark.parametrize("rule,message", [
    (CustomRule("pattern", "Kod", "PRJ", "MASK"), "en az bir #"),
    (CustomRule("keyword", "Gizli", "pro*je", "MASK"), "* içeremez"),
    (CustomRule("keyword", "x", "proje", "MASK"), "Etiket"),
    (CustomRule("keyword", "--", "proje", "MASK"), "Etiket"),
    (CustomRule("regex", "Kod", "a+", "MASK"), "Kural türü"),                         # ham regex yok
    (CustomRule("keyword", "Gizli", "proje", "LOG"), "Eylem"),
])
def test_invalid_custom_rules(rule, message):
    with pytest.raises(AppError) as e:
        validated_rules(Rules(custom=(rule,)), PACK, 30, 10)
    assert e.value.code == "validation_error" and message in e.value.message


def test_limits_duplicates_and_unknown_entities():
    rules = tuple(CustomRule("keyword", "Kelime", f"kelime {i}", "MASK") for i in range(3))
    with pytest.raises(AppError) as e:
        validated_rules(Rules(custom=rules), PACK, 2, 10)
    assert (e.value.code, e.value.status) == ("guardrail_rule_limit_reached", 409)
    dup = (CustomRule("keyword", "A1", "Proje", "MASK"), CustomRule("keyword", "B1", "proje", "BLOCK"))
    with pytest.raises(AppError, match="validation_error"):
        validated_rules(Rules(custom=dup), PACK, 30, 10)
    with pytest.raises(AppError) as e:
        validated_rules(Rules(entities={"ehliyet": EntityRule(True, "MASK")}), PACK, 30, 10)
    assert "ehliyet" in e.value.message


def test_checksums():
    assert tckn_valid("10000000146") and tckn_valid("12345678950")
    assert not tckn_valid("12345678902") and not tckn_valid("02345678950") and not tckn_valid("1234567895")
    assert iban_valid("TR33 0006 1005 1978 6457 8413 26") and iban_valid("tr330006100519786457841326")
    assert iban_valid("DE89370400440532013000")
    assert not iban_valid("TR33 0006 1005 1978 6457 8413 27") and not iban_valid("TR33-0006") and not iban_valid("TR")
