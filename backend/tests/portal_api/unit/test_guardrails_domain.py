"""Koruma kuralları alanı (ADR-019): KVKK paketi örnekleri, kalıp → desen, doğrulama, LiteLLM parametreleri."""
import re
import time
from pathlib import Path

import pytest

from hisar_core.errors import AppError
from portal_api.adapters.guardrail_pack import load_pack
from portal_api.domain.guardrails import (CustomRule, EntityRule, GuardrailSettings, litellm_params, pattern_name,
                                          preview, template_regex)

PACK = load_pack(Path(__file__).resolve().parents[4] / "catalog" / "guardrails" / "kvkk.yaml")


def _only(slug: str, action="MASK") -> GuardrailSettings:
    return GuardrailSettings(enabled=True, entities={e.slug: EntityRule(e.slug == slug, action) for e in PACK.entities})


@pytest.mark.parametrize("entity", PACK.entities, ids=lambda e: e.slug)
def test_pack_examples(entity):
    assert entity.examples_match and entity.examples_no_match, "her desenin iki yönlü örneği olmalı"
    settings = _only(entity.slug)
    for text in entity.examples_match:
        out = preview(settings, PACK, text)
        assert out.findings and f"[{entity.label}_REDACTED]" in out.text, (entity.slug, text, out.text)
    for text in entity.examples_no_match:
        assert preview(settings, PACK, text).text == text, (entity.slug, text)


def test_defaults_mask_mixed_text_and_off_entities_stay():
    settings = GuardrailSettings.defaults(PACK)
    assert not settings.enabled and litellm_params(settings, PACK) is None       # kurulumda kapalı
    on = GuardrailSettings(enabled=True, entities=settings.entities)
    text = ("Ayşe'nin TCKN'si 10000000146, IBAN TR33 0006 1005 1978 6457 8413 26, tel 0532 123 45 67, "
            "e-posta ayse@ornek.com.tr, aracı 34 ABC 123.")
    out = preview(on, PACK, text)
    assert out.text == ("Ayşe'nin TCKN'si [TCKN_REDACTED], IBAN [IBAN_REDACTED], tel [TELEFON_REDACTED], "
                        "e-posta [EPOSTA_REDACTED], aracı 34 ABC 123.")
    assert {f.label for f in out.findings} == {"TCKN", "IBAN", "TELEFON", "EPOSTA"}   # plaka varsayılan kapalı


def test_block_returns_rule_and_keeps_text():
    out = preview(_only("tckn", "BLOCK"), PACK, "No: 10000000146")
    assert out.blocked_by == "TCKN" and out.text == "No: 10000000146"


def test_custom_keyword_and_template():
    settings = GuardrailSettings(enabled=True, custom=(
        CustomRule("kelime", "Proje", "Proje Kartal", "MASK"),
        CustomRule("kalip", "Proje kodu", "PRJ-####", "MASK")))
    out = preview(settings.validated(PACK, 30), PACK, "proje kartal PRJ-2024 ve PRJ-20245, XPRJ-2024")
    assert out.text == "[KEYWORD_REDACTED] [PROJE_KODU_REDACTED] ve PRJ-20245, XPRJ-2024"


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
    (CustomRule("kalip", "Kod", "PRJ", "MASK"), "en az bir #"),
    (CustomRule("kelime", "Gizli", "pro*je", "MASK"), "* içeremez"),
    (CustomRule("kelime", "x", "proje", "MASK"), "Etiket"),
    (CustomRule("kelime", "--", "proje", "MASK"), "Etiket"),
    (CustomRule("regex", "Kod", "a+", "MASK"), "Kural türü"),                         # ham regex yok
    (CustomRule("kelime", "Gizli", "proje", "LOG"), "Eylem"),
])
def test_invalid_custom_rules(rule, message):
    with pytest.raises(AppError) as e:
        GuardrailSettings(enabled=True, custom=(rule,)).validated(PACK, 30)
    assert e.value.code == "validation_error" and message in e.value.message


def test_limits_duplicates_and_unknown_entities():
    rules = tuple(CustomRule("kelime", "Kelime", f"kelime {i}", "MASK") for i in range(3))
    with pytest.raises(AppError) as e:
        GuardrailSettings(enabled=True, custom=rules).validated(PACK, 2)
    assert e.value.code == "guardrail_rule_limit_reached"
    dup = (CustomRule("kelime", "A1", "Proje", "MASK"), CustomRule("kelime", "B1", "proje", "BLOCK"))
    with pytest.raises(AppError, match="validation_error"):
        GuardrailSettings(enabled=True, custom=dup).validated(PACK, 30)
    with pytest.raises(AppError) as e:
        GuardrailSettings(enabled=True, entities={"ehliyet": EntityRule(True, "MASK")}).validated(PACK, 30)
    assert "ehliyet" in e.value.message


def test_with_pack_fills_new_entities_with_defaults():
    stored = GuardrailSettings(enabled=True, entities={"tckn": EntityRule(False, "BLOCK")})
    merged = stored.with_pack(PACK)
    assert merged.entities["tckn"] == EntityRule(False, "BLOCK")
    assert merged.entities["eposta"] == EntityRule(True, "MASK") and merged.entities["plaka"].enabled is False


def test_litellm_params():
    settings = GuardrailSettings(enabled=True, scan_output=True, scan_documents=False, entities={
        e.slug: EntityRule(e.slug == "iban", "BLOCK") for e in PACK.entities},
        custom=(CustomRule("kelime", "Gizli", "Proje Kartal", "MASK"),)).validated(PACK, 30)
    params = litellm_params(settings, PACK)
    assert params["guardrail"] == "litellm_content_filter" and params["default_on"] is False
    assert params["mode"] == ["pre_call", "post_call"]
    assert params["patterns"] == [{"pattern_type": "regex", "name": "IBAN", "pattern": PACK.entity("iban").pattern,
                                   "action": "BLOCK"}]
    assert params["blocked_words"] == [{"keyword": "proje kartal", "action": "MASK"}]
    assert "pattern_redaction_format" not in params                               # LiteLLM yok sayıyor (ölçüldü)
    assert params["skip_system_message_in_guardrail"] is True and params["skip_tool_message_in_guardrail"] is True
    off = GuardrailSettings(enabled=True, entities={e.slug: EntityRule(False, "MASK") for e in PACK.entities})
    assert litellm_params(off, PACK) is None                                       # etkin kural yok → bağ kalkar


def test_preview_text_limit():
    with pytest.raises(AppError):
        preview(_only("tckn"), PACK, "x" * 4001)


def test_settings_round_trip():
    s = GuardrailSettings(enabled=True, scan_output=True, entities={"tckn": EntityRule(True, "BLOCK")},
                          custom=(CustomRule("kalip", "Kod", "AB-##", "MASK"),))
    assert GuardrailSettings.from_dict(s.to_dict()) == s
