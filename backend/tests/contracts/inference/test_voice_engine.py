"""inference `SpeakerRegistry` ve `SpeechStreamer` (ANAYASA §9 sözleşme testi; DZ3 A1). Aynı testler sahtelere
(`FakeSpeakerRegistry`, `FakeSpeechStreamer`) ve gerçek uygulamalara: `OmniSpeakers` / `OmniSpeechStream` → canlı
vLLM-Omni ses motoru (katalogdaki `omni = true` tts modeli; kurucular `speaker_registry`, `speech_streamer`;
`make test-live`). Gerçek taraf dış bileşene (GPU'daki ses motoru; LiteLLM'den geçmeyen tek istisna) gittiği için
canlı; yerel katalogda (Ollama) motor yoksa atlanır. SSE çözümü birim testinde (tests/modules/voice/test_speech_stream.py).

Kullanıcı tarafı — voice (`SpeakerSync` kurum sesi ve hazır ses kaydı, akışlı seslendirme `SpeechService.stream`)
şuna dayanır:
- yüklenen ses adı kayıt defterinde görünür, silinince gider; olmayanı silmek sessiz; motor erişilemezse
  `voice_engine_unavailable` (502);
- akış başlıksız 16 bit tek kanal PCM parçaları verir (`rate` Hz, parça uzunluğu çift), ilk parça bütün sesi
  beklemeden; motor erişilemezse `speech_unavailable` (502).
"""
from dataclasses import dataclass
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from modules.inference.adapters.omni_speakers import OmniSpeakers, speaker_registry
from modules.inference.adapters.omni_stream import OmniSpeechStream, speech_streamer
from modules.inference.contract import SpeakerRegistry, SpeechStreamer
from tests.contracts.inference.fakes import FakeSpeakerRegistry, FakeSpeechStreamer
from tests.contracts.inference.live import DEAD, live_catalog, ops_settings, wav


@dataclass
class Side:
    registry: SpeakerRegistry
    streamer: SpeechStreamer
    dead_registry: SpeakerRegistry
    dead_streamer: SpeechStreamer


@pytest.fixture(params=["sahte", pytest.param("omni", marks=pytest.mark.live)])
async def side(request):
    if request.param == "sahte":
        down = FakeSpeakerRegistry()
        down.down = True
        yield Side(FakeSpeakerRegistry(), FakeSpeechStreamer(b"\x00\x01" * 240, b"\x02\x03" * 480, rate=48_000),
                   down, FakeSpeechStreamer(down=True))
        return
    import httpx
    cat = live_catalog("tts")
    key = ops_settings().vllm_api_key
    async with httpx.AsyncClient(timeout=120) as http:
        registry, streamer = speaker_registry(cat, http, key), speech_streamer(cat, http, key)
        if registry is None or streamer is None:
            pytest.skip("katalogdaki tts modeli vLLM-Omni değil")
        yield Side(registry, streamer, OmniSpeakers(http, DEAD, key, timeout_s=5),
                   OmniSpeechStream(http, DEAD, cat.name("tts"), key, timeout_s=5))


async def test_registry_upload_list_delete(side):
    reg, name = side.registry, f"sozlesme{uuid4().hex[:12]}"
    try:
        await reg.upload(name, wav(3.0), "sample.wav", "audio/wav", consent="sozlesme-testi")
        assert name in await reg.names()
        await reg.delete(name)
        assert name not in await reg.names()
    finally:
        await reg.delete(name)                                   # olmayanı silmek sessiz


async def test_stream_yields_pcm_chunks(side):
    s = side.streamer
    assert isinstance(s.rate, int) and s.rate > 0
    chunks = [c async for c in s.stream("Merhaba, bu bir deneme.", "default")]
    assert chunks and all(isinstance(c, bytes) and c and len(c) % 2 == 0 for c in chunks)


async def test_unreachable_engine(side):
    for call, code in ((side.dead_registry.names(), "voice_engine_unavailable"),
                       (side.dead_registry.upload("x", b"x", "a.wav", "audio/wav", "c"), "voice_engine_unavailable")):
        with pytest.raises(AppError) as exc:
            await call
        assert (exc.value.code, exc.value.status) == (code, 502)
    with pytest.raises(AppError) as exc:
        _ = [c async for c in side.dead_streamer.stream("x", "default")]
    assert (exc.value.code, exc.value.status) == ("speech_unavailable", 502)
