"""RE adım 4: asistan tanımında (`reasoning_effort`) ve ses kanalında (`voice.reasoning_effort`) düşünme seviyesi.
Rolün modelinin yeteneği verilince onun listesine göre, verilmeyince yalnızca seviye adına göre denetlenir; listede
olmayan 422 (`field` adıyla). Boş değer sözlüğe yazılmaz (kayıtlı sürümlerin parmak izi değişmez, K1); şablon ve
paket taşımaz, dışa aktarma yazmaz, şablon güncellemesi asistanın değerini korur."""
from dataclasses import replace

import pytest

from hisar_core.errors import AppError
from modules.inference.contract import ReasoningEffort, ReasoningSpec
from modules.studio.adapters.catalog_files import load_skills
from modules.studio.contract import Definition, VoiceChannel, fingerprint
from modules.studio.domain.template_export import export_template
from modules.studio.domain.template_rules import parse_template
from modules.studio.domain.template_update import apply_template
from tests.modules.studio.test_retrieval_mode import CATALOG, COLLECTION, STORED, STORED_FINGERPRINT

E = ReasoningEffort
QWEN4 = ReasoningSpec((E.NONE, E.LOW, E.HIGH, E.XHIGH), E.NONE, E.HIGH)
SPECS = {"strong": QWEN4, "medium": None}                        # medium: yeteneği olmayan model (yerel 14B gibi)
RAW = {"slug": "belge-ayar", "name": "Belge", "description": "Açıklama", "model": "strong",
       "tools": ["search_documents"], "system_prompt": "Talimat"}


def _defn(effort: ReasoningEffort | None = None, model: str = "strong",
          voice: VoiceChannel | None = None) -> Definition:
    return Definition(model, "Talimat", ("search_documents",), reasoning_effort=effort, voice=voice)


def test_level_in_model_list_is_kept_and_round_trips():
    d = _defn(E.HIGH, voice=VoiceChannel("ebru", reasoning_effort=E.NONE)).validated(6, reasoning=SPECS)
    assert (d.reasoning_effort, d.voice and d.voice.reasoning_effort) == (E.HIGH, E.NONE)
    assert d.to_dict()["reasoning_effort"] == "high" and d.to_dict()["voice"]["reasoning_effort"] == "none"
    assert Definition.from_dict(d.to_dict()) == d


@pytest.mark.parametrize("effort,model,voice_effort,field", [
    (E.MEDIUM, "strong", None, "reasoning_effort"),                    # model bu seviyeyi açmamış
    (E.HIGH, "medium", None, "reasoning_effort"),                      # yeteneği olmayan model: hiçbir seviye geçmez
    (E.NONE, "medium", None, "reasoning_effort"),
    (None, "strong", E.MAX, "voice.reasoning_effort"),                 # ses kanalı da rolün modelinin listesiyle
    (None, "medium", E.NONE, "voice.reasoning_effort"),
])
def test_level_outside_model_list_is_rejected_with_field(effort, model, voice_effort, field):
    voice = VoiceChannel("ebru", reasoning_effort=voice_effort) if voice_effort else None
    with pytest.raises(AppError) as e:
        _defn(effort, model, voice).validated(6, reasoning=SPECS)
    assert (e.value.code, e.value.status) == ("validation_error", 422)
    assert e.value.details == [{"field": field, "issue": "unsupported"}]
    assert e.value.message == "Bu model bu düşünme seviyesini desteklemiyor"


def test_without_capabilities_only_the_name_is_checked():
    """Taslak ve ölçüm kurulumu (yetenek verilmez): kapalı ad listesindeki her seviye geçer."""
    assert _defn(E.MAX, "medium").validated(6).reasoning_effort is E.MAX
    assert _defn(None).validated(6, reasoning=SPECS).reasoning_effort is None        # boş: hiçbir modelde hata yok


def test_empty_is_not_written_and_stored_fingerprint_is_unchanged():
    """K1: mevcut asistanlar alan boş; sözlük, sürüm ve parmak izi aynı kalır (ses kanalında da)."""
    d = Definition.from_dict(STORED)
    assert d.reasoning_effort is None and "reasoning_effort" not in d.to_dict()
    assert d.to_dict() == STORED and fingerprint(d, [COLLECTION]) == STORED_FINGERPRINT
    voiced = {**STORED, "voice": VoiceChannel("ebru").to_dict()}
    assert "reasoning_effort" not in Definition.from_dict(voiced).to_dict()["voice"]
    assert Definition.from_dict(voiced).to_dict() == voiced
    assert "reasoning_effort" not in _defn(None).validated(6, reasoning=SPECS).to_dict()
    chosen = Definition.from_dict({**STORED, "reasoning_effort": "high"})
    assert fingerprint(chosen, [COLLECTION]) != STORED_FINGERPRINT


def test_broken_stored_value_is_dropped():
    for bad in ("çok", 3, True, None, ["high"]):
        assert Definition.from_dict({**STORED, "reasoning_effort": bad}).reasoning_effort is None
        assert VoiceChannel.from_dict({"voice": "ebru", "reasoning_effort": bad}).reasoning_effort is None


@pytest.mark.parametrize("raw", [{**RAW, "reasoning_effort": "high"},
                                 {**RAW, "voice": {"voice": "ebru", "reasoning_effort": "none"}}])
def test_template_does_not_carry_reasoning(raw):
    with pytest.raises(AppError) as e:
        parse_template(raw, max_tools=6, known_skills=set())
    assert (e.value.code, e.value.status) == ("template_invalid", 422) and "reasoning_effort" in e.value.message


def test_template_export_does_not_write_reasoning():
    args = dict(catalog_skills=frozenset(load_skills(CATALOG / "skills")), cards=(), collections=0, groups=0,
                max_tools=6)
    doc = export_template("belge", "Belge", "Açıklama", _defn(E.HIGH, voice=VoiceChannel(reasoning_effort=E.LOW)),
                          **args).document
    assert "reasoning_effort" not in str(doc)
    assert parse_template(doc, max_tools=6, known_skills=set()).definition.reasoning_effort is None


def test_template_update_keeps_the_assistant_values():
    template = parse_template(RAW, max_tools=6, known_skills=set()).definition
    current = _defn(E.HIGH, voice=VoiceChannel("ebru", reasoning_effort=E.NONE))
    assert apply_template(current, template, frozenset()).reasoning_effort is E.HIGH
    assert apply_template(current, template, frozenset()).voice is None             # şablonda ses kanalı yok
    voiced = replace(template, voice=VoiceChannel("selin"))
    updated = apply_template(current, voiced, frozenset()).voice
    assert updated == VoiceChannel("selin", reasoning_effort=E.NONE)        # şablonun kanalı, kurumun seviyesi
