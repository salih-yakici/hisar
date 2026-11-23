"""SpeechEngine bağdaştırıcıları (ADR-088): aile models.toml'dan seçilir, rol yoksa uç kapalı, bilinmeyen aile süreci
açmaz; çağrı rolün adıyla ve çağıranın anahtarıyla geçide gider."""
import tomllib
from copy import deepcopy

import pytest

from hisar_core.config import INFRA_DIR
from modules.inference.domain.catalog import parse
from modules.voice.adapters.engines import build_engines
from modules.voice.adapters.voxcpm_synthesizer import VoxCpmSynthesizer
from modules.voice.adapters.whisper_transcriber import WhisperTranscriber
from modules.voice.contract import SpeechRequest, TranscriptionRequest
from tests.contracts.inference.fakes import FakeAudioGateway

RAW = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))



def test_families_come_from_the_catalog_and_local_has_no_engines():
    stt, tts = build_engines(parse(RAW, "vllm"), FakeAudioGateway())
    assert isinstance(stt, WhisperTranscriber) and isinstance(tts, VoxCpmSynthesizer)
    assert build_engines(parse(RAW, "ollama"), FakeAudioGateway()) == (None, None)


def test_unknown_family_stops_the_process():
    raw = deepcopy(RAW)
    raw["vllm"]["models"]["voxcpm2"]["family"] = "kokoro"
    with pytest.raises(RuntimeError, match="kokoro"):
        build_engines(parse(raw, "vllm"), FakeAudioGateway())


async def test_whisper_sends_only_given_fields_with_the_role_name():
    gateway = FakeAudioGateway()
    stt, _ = build_engines(parse(RAW, "vllm"), gateway)
    out = await stt.transcribe("sk-kurum", TranscriptionRequest(b"RIFF", "a.wav", "audio/wav", "verbose_json",
                                                                language="tr", timestamps=("segment",)))
    key, model, _, fields = gateway.stt
    assert (key, model) == ("sk-kurum", parse(RAW, "vllm").name("stt")) and out.body == b'{"text": "merhaba"}'
    assert fields == {"response_format": "verbose_json", "language": "tr"}       # vLLM zaman düzeyini okumaz


async def test_voxcpm_sends_the_engine_voice_not_the_catalog_id():
    gateway = FakeAudioGateway()
    _, tts = build_engines(parse(RAW, "vllm"), gateway)
    audio = await tts.synthesize("sk-kurum", SpeechRequest("Merhaba", "varsayilan", "wav", 1.2), "default")
    assert gateway.tts[2] == {"input": "Merhaba", "voice": "default", "response_format": "wav", "speed": 1.2}
    assert audio.media_type == "audio/wav"


async def test_voxcpm_forwards_instructions_only_when_given():
    gateway = FakeAudioGateway()
    _, tts = build_engines(parse(RAW, "vllm"), gateway)
    await tts.synthesize("sk", SpeechRequest("Merhaba", instructions="A young woman, warm voice"), "default")
    assert gateway.tts[2]["instructions"] == "A young woman, warm voice"
