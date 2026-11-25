"""Genel ses API'si (ADR-088): anahtar uçta, kısıt ve ses kataloğu serviste, ses akış olarak döner; rol yoksa 503."""
import tomllib
import uuid

import httpx
import pytest

from hisar_core.config import INFRA_DIR
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.inference.domain.catalog import parse
from modules.platform.contract import ApiKeyIdentity
from modules.voice.adapters.engines import build_engines
from modules.voice.adapters.yaml_voices import load_voices
from modules.voice.contract import VOICE_GENDERS, VOICE_TAGS
from modules.voice.services.speech_service import SpeechService
from tests.contracts.inference.fakes import FakeAudioGateway, FakeSpeechStreamer
from tests.contracts.voice.fakes import FakeSynthesisLog, FakeWatermarker

T = uuid.uuid4()
KEY = ApiKeyIdentity("sk-kurum", T, "team-1", "uygulama", {})
RAW = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
VOICES = load_voices(INFRA_DIR.parent / "catalog" / "voices")
AUTH = {"authorization": "Bearer sk-kurum"}


class Keys:
    async def authenticate(self, key):
        if key != "sk-kurum":
            raise AppError("invalid_api_key", 401, "geçersiz")
        return KEY


class Limits:
    values = {Limit.STT_FILE_MAX_BYTES: 1000, Limit.TTS_INPUT_CHARS: 20}

    async def get(self, tenant_id, limit):
        assert tenant_id == T
        return self.values[limit]


def _client(backend="vllm"):
    from apps.voice_service.main import create_app
    gateway = FakeAudioGateway()
    app = create_app()
    cat = parse(RAW, backend)
    app.state.api_keys = Keys()
    app.state.speech = SpeechService(*build_engines(cat, gateway), VOICES, Limits(), watermarker=FakeWatermarker(),
                                     syntheses=FakeSynthesisLog())
    app.state.models = {r: cat.name(r) for r in ("stt", "tts") if cat.has(r)}

    async def ceiling(tenant_id):
        return 1000
    app.state.stt_ceiling = ceiling
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t"), gateway


async def test_routes_require_a_valid_bearer_key():
    client, _ = _client()
    async with client as c:
        assert (await c.get("/v1/audio/voices")).status_code == 401
        r = await c.get("/v1/audio/voices", headers={"authorization": "Bearer yanlis"})
        assert (r.status_code, r.json()["error"]["code"]) == (401, "invalid_api_key")


async def test_voices_list_hides_the_engine_voice():
    client, _ = _client()
    async with client as c:
        r = await c.get("/v1/audio/voices", headers=AUTH)
    assert r.status_code == 200 and r.json()["voices"][0]["id"] == "default"
    assert "engine_voice" not in r.json()["voices"][0] and "family" not in r.json()["voices"][0]
    voices = r.json()["voices"]                                             # yanıtta yalnızca yeni değerler (DZ6)
    assert {v["gender"] for v in voices} - {None} <= set(VOICE_GENDERS)
    assert {t for v in voices for t in v["tags"]} <= set(VOICE_TAGS)


async def test_old_default_voice_id_is_a_synonym_in_requests():
    """§15 madde 35: istekteki `varsayilan` bir sürüm `default` olarak kabul edilir; modele ve kayda yeni kimlik gider."""
    client, gateway = _client()
    async with client as c:
        r = await c.post("/v1/audio/speech", headers=AUTH, json={"input": "Merhaba", "voice": "varsayilan"})
    assert r.status_code == 200 and gateway.tts[2]["voice"] == "default"


async def test_speech_streams_audio_and_ignores_the_openai_model_name():
    client, gateway = _client()
    async with client as c:
        r = await c.post("/v1/audio/speech", headers=AUTH, json={"model": "tts-1", "input": "Merhaba"})
    assert r.status_code == 200 and r.content == b"RIFF" and r.headers["content-type"] == "audio/wav"
    assert r.headers["x-hisar-model"] == parse(RAW, "vllm").name("tts")
    key, model, body = gateway.tts
    assert key == "sk-kurum" and model == parse(RAW, "vllm").name("tts") and body["voice"] == "default"


@pytest.mark.parametrize("body,status,code", [
    ({"input": "x" * 21}, 413, "text_too_long"),                         # kurum kısıtı (tts_input_chars)
    ({"input": "Merhaba", "voice": "alloy"}, 422, "unknown_voice"),
    ({"input": "Merhaba", "response_format": "aac"}, 422, "validation_error"),
])
async def test_speech_rejections(body, status, code):
    client, gateway = _client()
    async with client as c:
        r = await c.post("/v1/audio/speech", headers=AUTH, json=body)
    assert (r.status_code, r.json()["error"]["code"]) == (status, code) and not hasattr(gateway, "tts")


async def test_transcription_passes_form_fields_and_returns_the_gateway_body():
    client, gateway = _client()
    async with client as c:
        r = await c.post("/v1/audio/transcriptions", headers=AUTH, files={"file": ("a.wav", b"RIFF....", "audio/wav")},
                         data={"model": "whisper-1", "language": "tr", "prompt": "KVKK, SGK"})
    assert r.status_code == 200 and r.json() == {"text": "merhaba"}
    key, model, filename, fields = gateway.stt
    assert (key, model, filename) == ("sk-kurum", parse(RAW, "vllm").name("stt"), "a.wav")
    assert fields == {"response_format": "json", "language": "tr", "prompt": "KVKK, SGK"}


async def test_transcription_size_limit_is_checked_before_reading_the_body():
    client, gateway = _client()
    async with client as c:
        r = await c.post("/v1/audio/transcriptions", headers=AUTH,
                         files={"file": ("a.wav", b"x" * 70_000, "audio/wav")})
    assert (r.status_code, r.json()["error"]["code"]) == (413, "audio_too_large") and not hasattr(gateway, "stt")


async def test_local_backend_has_no_audio_roles_and_answers_503():
    client, _ = _client("ollama")
    async with client as c:
        r = await c.post("/v1/audio/speech", headers=AUTH, json={"input": "Merhaba"})
        assert (r.status_code, r.json()["error"]["code"]) == (503, "speech_disabled")
        r = await c.post("/v1/audio/transcriptions", headers=AUTH, files={"file": ("a.wav", b"RIFF", "audio/wav")})
        assert (r.status_code, r.json()["error"]["code"]) == (503, "speech_disabled")
        assert (await c.get("/v1/audio/voices", headers=AUTH)).json() == {"voices": []}


async def test_speech_sends_the_turkish_reading_unless_disabled():
    client, gateway = _client()
    async with client as c:
        assert (await c.post("/v1/audio/speech", headers=AUTH, json={"input": "Tutar 15 TL"})).status_code == 200
        assert gateway.tts[2]["input"] == "Tutar on beş lira"
        await c.post("/v1/audio/speech", headers=AUTH, json={"input": "Tutar 15 TL", "normalize": False})
        assert gateway.tts[2]["input"] == "Tutar 15 TL"


async def test_normalize_preview_marks_changes_without_a_model_call():
    client, gateway = _client("ollama")                                      # model yokken de çalışır
    async with client as c:
        r = await c.post("/v1/audio/normalize", headers=AUTH, json={"input": "Saat 09:30'da"})
        assert r.status_code == 200 and r.json()["spoken"] == "Saat dokuz otuzda"
        assert r.json()["changes"] == [{"start": 5, "end": 13, "original": "09:30'da", "spoken": "dokuz otuzda",
                                          "source": "rule"}]
        r = await c.post("/v1/audio/normalize", headers=AUTH, json={"input": "x" * 21})
        assert (r.status_code, r.json()["error"]["code"]) == (413, "text_too_long")
    assert not hasattr(gateway, "tts")


@pytest.mark.parametrize("data", [{"response_format": "srt"}, {"response_format": "verbose_json",
                                                             "timestamp_granularities[]": "word"}])
async def test_whisper_family_rejects_what_the_model_cannot_do(data):
    client, gateway = _client()
    async with client as c:
        r = await c.post("/v1/audio/transcriptions", headers=AUTH, files={"file": ("a.wav", b"RIFF", "audio/wav")},
                         data=data)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error") and not hasattr(gateway, "stt")


async def test_detect_takes_a_multipart_file_and_reports_the_origin():
    from modules.voice.domain.watermark import tenant_code
    from modules.voice.ports import Reading
    client, _ = _client()
    client._transport.app.state.speech._watermarker = FakeWatermarker(Reading(1.0, tenant_code(T), 3_000))
    async with client as c:
        assert (await c.post("/v1/audio/detect", files={"file": ("a.wav", b"RIFF")})).status_code == 401
        r = await c.post("/v1/audio/detect", headers=AUTH, files={"file": ("a.wav", b"RIFF", "audio/wav")})
        assert r.status_code == 200
        assert r.json() == {"watermarked": True, "probability": 1.0, "origin": "tenant", "duration_ms": 3000,
                            "matches": []}
        missing = await c.post("/v1/audio/detect", headers=AUTH, files={"other": ("a.wav", b"RIFF")})
        assert missing.json()["error"]["code"] == "validation_error"
        big = await c.post("/v1/audio/detect", headers=AUTH, files={"file": ("a.wav", b"x" * 70_000)})
        assert (big.status_code, big.json()["error"]["code"]) == (413, "audio_too_large")


async def test_speech_passes_instructions_and_limits_length():
    client, gateway = _client()
    async with client as c:
        ok = await c.post("/v1/audio/speech", headers=AUTH, json={"input": "Merhaba", "instructions": "Genç bir kadın"})
        long = await c.post("/v1/audio/speech", headers=AUTH, json={"input": "Merhaba", "instructions": "x" * 501})
    assert ok.status_code == 200 and gateway.tts[2]["instructions"] == "Genç bir kadın"
    assert long.status_code == 422


async def test_speech_stream_flag_streams_pcm_or_says_it_is_off():
    """Akış kapalı kurulumda stream: true açıklamalı 409 (akışsız yol bozulmaz); açıkken pcm parçaları gelir."""
    client, _ = _client()
    async with client as c:
        r = await c.post("/v1/audio/speech", headers=AUTH, json={"input": "Merhaba", "stream": True,
                                                                  "response_format": "pcm"})
        assert r.status_code == 409 and r.json()["error"]["code"] == "streaming_unavailable"
    client, _ = _client()
    app = client._transport.app
    app.state.speech._streamer = FakeSpeechStreamer(b"x" * 9600)
    async with client as c:
        r = await c.post("/v1/audio/speech", headers=AUTH, json={"input": "Merhaba", "stream": True,
                                                                  "response_format": "pcm"})
    assert r.status_code == 200 and r.headers["content-type"] == "audio/pcm" and len(r.content) == 9600
