"""SpeechEngine bağdaştırıcıları (ADR-088): aile models.toml'dan seçilir, rol yoksa uç kapalı, bilinmeyen aile süreci
açmaz; çağrı rolün adıyla ve çağıranın anahtarıyla geçide gider."""
import tomllib
from copy import deepcopy

import pytest

from hisar_core.config import INFRA_DIR
from modules.inference.contract import AudioStream
from modules.inference.domain.catalog import parse
from modules.voice.adapters.engines import VoxCpmSynthesizer, WhisperTranscriber, build_engines
from modules.voice.contract import SpeechRequest, TranscriptionRequest

RAW = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))


class Gateway:
    async def transcribe(self, key, model, audio, filename, content_type, fields):
        self.stt = (key, model, filename, dict(fields))
        return b'{"text": "merhaba"}', "application/json"

    async def speech(self, key, model, body):
        self.tts = (key, model, dict(body))

        async def chunks():
            yield b"RIFF"

        async def close():
            pass
        return AudioStream("audio/wav", chunks(), close)


def test_families_come_from_the_catalog_and_local_has_no_engines():
    stt, tts = build_engines(parse(RAW, "vllm"), Gateway())
    assert isinstance(stt, WhisperTranscriber) and isinstance(tts, VoxCpmSynthesizer)
    assert build_engines(parse(RAW, "ollama"), Gateway()) == (None, None)


def test_unknown_family_stops_the_process():
    raw = deepcopy(RAW)
    raw["vllm"]["models"]["voxcpm2"]["family"] = "kokoro"
    with pytest.raises(RuntimeError, match="kokoro"):
        build_engines(parse(raw, "vllm"), Gateway())


async def test_whisper_sends_only_given_fields_with_the_role_name():
    gateway = Gateway()
    stt, _ = build_engines(parse(RAW, "vllm"), gateway)
    out = await stt.transcribe("sk-kurum", TranscriptionRequest(b"RIFF", "a.wav", "audio/wav", "verbose_json",
                                                                language="tr", timestamps=("segment",)))
    key, model, _, fields = gateway.stt
    assert (key, model) == ("sk-kurum", parse(RAW, "vllm").name("stt")) and out.body == b'{"text": "merhaba"}'
    assert fields == {"response_format": "verbose_json", "language": "tr"}       # vLLM zaman düzeyini okumaz


async def test_voxcpm_sends_the_engine_voice_not_the_catalog_id():
    gateway = Gateway()
    _, tts = build_engines(parse(RAW, "vllm"), gateway)
    audio = await tts.synthesize("sk-kurum", SpeechRequest("Merhaba", "varsayilan", "wav", 1.2), "default")
    assert gateway.tts[2] == {"input": "Merhaba", "voice": "default", "response_format": "wav", "speed": 1.2}
    assert audio.media_type == "audio/wav"


async def test_voxcpm_forwards_instructions_only_when_given():
    gateway = Gateway()
    _, tts = build_engines(parse(RAW, "vllm"), gateway)
    await tts.synthesize("sk", SpeechRequest("Merhaba", instructions="A young woman, warm voice"), "default")
    assert gateway.tts[2]["instructions"] == "A young woman, warm voice"
