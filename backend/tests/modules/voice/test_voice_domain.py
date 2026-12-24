"""Ses kataloğu ve istek doğrulaması (ADR-088): katalog bozuksa süreç açılmaz; kısıt ve biçim uçta değil serviste."""
from copy import deepcopy

import pytest

from hisar_core.config import INFRA_DIR
from hisar_core.errors import AppError
from modules.voice.adapters.yaml_voices import load_voices
from modules.voice.contract import (
    CALL_VOICE,
    DEFAULT_VOICE,
    VOICE_GENDERS,
    VOICE_TAGS,
    SpeechRequest,
    TranscriptionRequest,
)
from modules.voice.domain.requests import check_speech, check_transcription
from modules.voice.domain.voices import (
    VoiceCatalogError,
    call_voice,
    for_family,
    parse_voices,
    preset_voices,
    voice_id,
)

GOOD = {"id": "ayse", "name": "Ayşe", "tags": ["call_center"], "language": "tr", "family": "voxcpm",
        "engine_voice": "ayse_v1"}


def test_repository_catalog_has_the_default_voice_for_the_tts_family():
    voices = load_voices(INFRA_DIR.parent / "catalog" / "voices")
    found = for_family(voices, "voxcpm")
    assert found["default"].engine_voice == "default" and found["default"].voice.language == "tr"


@pytest.mark.parametrize("mutate,message", [
    (lambda r: r.update(id="Büyük"), "id"),
    (lambda r: r.update(tags=["radyo"]), "tags"),
    (lambda r: r.update(tags=[]), "tags"),
    (lambda r: r.pop("engine_voice"), "engine_voice"),
    (lambda r: r.update(name=" "), "name"),
    (lambda r: r.update(tags=["cagri_merkezi"]), "tags"),          # eski değer katalogda geçersiz (DZ6)
    (lambda r: r.update(gender="kadin"), "gender"),
])
def test_broken_catalog_entry_is_rejected(mutate, message):
    raw = deepcopy(GOOD)
    mutate(raw)
    with pytest.raises(VoiceCatalogError, match=message):
        parse_voices([("x.yaml", raw)])


def test_repository_catalog_uses_only_the_written_value_sets():
    """Katalog dosyaları yalnızca yeni değerleri taşır (DZ6); kümeler sözleşmeden."""
    voices = [v.voice for v in load_voices(INFRA_DIR.parent / "catalog" / "voices")]
    assert {t for v in voices for t in v.tags} <= set(VOICE_TAGS)
    assert {v.gender for v in voices} - {None} <= set(VOICE_GENDERS)


def test_old_voice_id_maps_to_the_new_one_and_others_pass_through():
    assert voice_id("varsayilan") == DEFAULT_VOICE
    assert voice_id(DEFAULT_VOICE) == DEFAULT_VOICE and voice_id("zeynep") == "zeynep"


def test_duplicate_id_and_missing_default_voice_are_rejected():
    with pytest.raises(VoiceCatalogError, match="tekil"):
        parse_voices([("a.yaml", GOOD), ("b.yaml", GOOD)])
    with pytest.raises(VoiceCatalogError, match="default"):
        for_family(parse_voices([("a.yaml", GOOD)]), "voxcpm")


DEFAULT = {**GOOD, "id": "default", "name": "Varsayılan", "engine_voice": "default"}
DURU = {**GOOD, "id": "duru", "name": "Duru", "engine_voice": "hpduru", "sample": "samples/duru.wav"}


def test_repository_catalog_passes_the_call_voice_check():
    """Kabul 6 (GSS Y8): deponun kataloğunda görüşme sesi örnekli, örneksiz hazır ses yalnız varsayılan ses."""
    presets = preset_voices(load_voices(INFRA_DIR.parent / "catalog" / "voices"), "voxcpm", registry=True)
    assert presets.sampleless == {DEFAULT_VOICE} and CALL_VOICE in presets.sampled and presets.ready


@pytest.mark.parametrize("items,message", [
    ([DEFAULT], "görüşme sesi"),                                                  # görüşme sesi yok
    ([DEFAULT, {**DURU, "sample": None}], "görüşme sesi"),                        # görüşme sesi örneksiz
    ([DEFAULT, DURU, GOOD], "örneksiz hazır ses yalnız"),                        # ikinci örneksiz hazır ses
])
def test_catalog_without_a_sampled_call_voice_or_with_another_sampleless_preset_is_rejected(items, message):
    voices = parse_voices([(f"{i}.yaml", {k: v for k, v in raw.items() if v is not None})
                           for i, raw in enumerate(items)])
    with pytest.raises(VoiceCatalogError, match=message):
        for_family(voices, "voxcpm")
    with pytest.raises(VoiceCatalogError, match=message):                       # bileşimin açılış yolu da (Y9)
        preset_voices(voices, "voxcpm", registry=True)


def test_other_family_is_not_checked_against_this_family():
    voices = parse_voices([("a.yaml", DEFAULT), ("b.yaml", DURU), ("c.yaml", {**GOOD, "family": "baska"})])
    assert list(for_family(voices, "voxcpm")) == ["default", "duru"]


def test_presets_without_a_tts_role_still_resolve_the_sampleless_voice_but_are_not_ready():
    voices = load_voices(INFRA_DIR.parent / "catalog" / "voices")
    presets = preset_voices(voices, None, registry=True)
    assert not presets.ready and call_voice(presets, DEFAULT_VOICE) == CALL_VOICE
    assert not preset_voices(voices, "voxcpm", registry=False).ready


def _stt(**kw):
    return TranscriptionRequest(**({"audio": b"RIFF", "filename": "a.wav", "content_type": "audio/wav"} | kw))


@pytest.mark.parametrize("request_,code", [
    (_stt(audio=b""), "validation_error"),
    (_stt(audio=b"x" * 11), "audio_too_large"),
    (_stt(response_format="docx"), "validation_error"),
    (_stt(timestamps=("word",)), "validation_error"),                     # yalnızca verbose_json ile
    (_stt(response_format="verbose_json", timestamps=("char",)), "validation_error"),
    (_stt(language="tr-TR"), "validation_error"),
    (_stt(prompt="x" * 1001), "validation_error"),
    (_stt(temperature=2.0), "validation_error"),
])
def test_invalid_transcription_request(request_, code):
    with pytest.raises(AppError) as e:
        check_transcription(request_, ("json", "verbose_json"), max_bytes=10)
    assert e.value.code == code


def test_valid_transcription_request_with_word_timestamps():
    check_transcription(_stt(response_format="verbose_json", timestamps=("word",), language="tr", prompt="KVKK"),
                        ("json", "verbose_json"), max_bytes=10)


@pytest.mark.parametrize("request_,code", [
    (SpeechRequest("   "), "validation_error"),
    (SpeechRequest("x" * 11), "text_too_long"),
    (SpeechRequest("Merhaba", response_format="aac"), "validation_error"),
    (SpeechRequest("Merhaba", speed=5.0), "validation_error"),
])
def test_invalid_speech_request(request_, code):
    with pytest.raises(AppError) as e:
        check_speech(request_, ("wav", "mp3"), max_chars=10)
    assert e.value.code == code
