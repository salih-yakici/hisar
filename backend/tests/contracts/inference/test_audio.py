"""inference `AudioGateway` (ANAYASA §9 sözleşme testi; DZ3 A1). Aynı testler sahteye (`FakeAudioGateway`) ve gerçek
uygulamaya (`LiteLLMAudio` → canlı LiteLLM, `stt` / `tts` rolleri; `make test-live`). Gerçek taraf dış bileşene (model
geçidi ve ses modelleri) gittiği için canlı; yerel katalogda ses rolleri yoksa atlanır. Yanıt eşlemesinin ayrıntısı
sahte geçitle tests/modules/inference/test_litellm_audio.py'de.

Kullanıcı tarafı — voice (`build_engines` transkripsiyon / seslendirme motorları, voice-service ve portal ses
stüdyosu) şuna dayanır:
- transkripsiyon istenen biçimde gövde ve içerik türü döner (json: `text` alanlı JSON);
- seslendirme ses akışı döner (`audio/*` türü, parçalar akar, `aclose` bağlantıyı bırakır);
- anahtarın ses modeline izni yoksa `voice_model_not_allowed` (403); geçit erişilemezse `gateway_unavailable` (502)
  — ham geçit iletisi aktarılmaz.
"""
import json
from dataclasses import dataclass
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from modules.inference.adapters.litellm_audio import LiteLLMAudio
from modules.inference.contract import AudioGateway
from tests.contracts.inference.fakes import FakeAudioGateway
from tests.contracts.inference.live import DEAD, litellm, live_catalog, wav

KEY = "sk-kurum"


@dataclass
class Side:
    gateway: AudioGateway
    key: str
    stt: str
    tts: str
    dead: AudioGateway                         # erişilemeyen geçit


@pytest.fixture(params=["sahte", pytest.param("litellm", marks=pytest.mark.live)])
async def side(request):
    if request.param == "sahte":
        yield Side(FakeAudioGateway(keys={KEY}), KEY, "hisar-stt", "hisar-tts", FakeAudioGateway(down=True))
        return
    cat = live_catalog("stt", "tts")
    async with litellm() as (http, master):
        yield Side(LiteLLMAudio(http, 120), master, cat.name("stt"), cat.name("tts"),
                   LiteLLMAudio(http, 5, base_url=DEAD))


async def test_transcription_returns_body_in_requested_format(side):
    body, media = await side.gateway.transcribe(side.key, side.stt, wav(), "ornek.wav", "audio/wav",
                                                {"response_format": "json", "language": "tr"})
    assert media.startswith("application/json") and isinstance(json.loads(body)["text"], str)


async def test_speech_streams_audio_and_releases_the_connection(side):
    stream = await side.gateway.speech(side.key, side.tts, {"input": "Merhaba", "voice": "default",
                                                            "response_format": "wav"})
    try:
        data = b"".join([chunk async for chunk in stream.chunks])
    finally:
        await stream.aclose()
    assert stream.media_type.startswith("audio/") and data


async def test_errors_are_mapped_without_gateway_text(side):
    bad = f"sk-yok-{uuid4().hex}"
    calls = [(side.gateway.transcribe(bad, side.stt, wav(0.2), "a.wav", "audio/wav", {"response_format": "json"}),
              "voice_model_not_allowed", 403),
             (side.gateway.speech(bad, side.tts, {"input": "x", "voice": "default"}), "voice_model_not_allowed", 403),
             (side.dead.transcribe(side.key, side.stt, wav(0.2), "a.wav", "audio/wav", {}), "gateway_unavailable", 502),
             (side.dead.speech(side.key, side.tts, {"input": "x"}), "gateway_unavailable", 502)]
    for call, code, status in calls:
        with pytest.raises(AppError) as exc:
            await call
        assert (exc.value.code, exc.value.status) == (code, status)
