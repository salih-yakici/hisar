"""Ses kataloğu ve istek doğrulaması (ADR-088): katalog bozuksa süreç açılmaz; kısıt ve biçim uçta değil serviste."""
from copy import deepcopy

import pytest

from hisar_core.config import INFRA_DIR
from hisar_core.errors import AppError
from modules.voice.adapters.yaml_voices import load_voices
from modules.voice.contract import SpeechRequest, TranscriptionRequest
from modules.voice.domain.requests import check_speech, check_transcription
from modules.voice.domain.voices import VoiceCatalogError, for_family, parse_voices

GOOD = {"id": "ayse", "name": "Ayşe", "tags": ["cagri_merkezi"], "language": "tr", "family": "voxcpm",
        "engine_voice": "ayse_v1"}


def test_repository_catalog_has_the_default_voice_for_the_tts_family():
    voices = load_voices(INFRA_DIR.parent / "catalog" / "voices")
    found = for_family(voices, "voxcpm")
    assert found["varsayilan"].engine_voice == "default" and found["varsayilan"].voice.language == "tr"


@pytest.mark.parametrize("mutate,message", [
    (lambda r: r.update(id="Büyük"), "id"),
    (lambda r: r.update(tags=["radyo"]), "tags"),
    (lambda r: r.update(tags=[]), "tags"),
    (lambda r: r.pop("engine_voice"), "engine_voice"),
    (lambda r: r.update(name=" "), "name"),
])
def test_broken_catalog_entry_is_rejected(mutate, message):
    raw = deepcopy(GOOD)
    mutate(raw)
    with pytest.raises(VoiceCatalogError, match=message):
        parse_voices([("x.yaml", raw)])


def test_duplicate_id_and_missing_default_voice_are_rejected():
    with pytest.raises(VoiceCatalogError, match="tekil"):
        parse_voices([("a.yaml", GOOD), ("b.yaml", GOOD)])
    with pytest.raises(VoiceCatalogError, match="varsayilan"):
        for_family(parse_voices([("a.yaml", GOOD)]), "voxcpm")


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
