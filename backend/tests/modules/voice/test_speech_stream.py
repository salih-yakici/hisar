"""Akışlı seslendirme (ADR-089 ek 4): vLLM-Omni SSE olayları çözülür (delta → PCM, done → bitiş, bozuk satır
atlanır); parçalar ilk ~0,2 sn, sonra ~0,5 sn boyunda birleşir (örnek sınırında); her parça kurumun koduyla
filigranlanır, seslendirme kaydı akış bitince yazılır; pcm dışı, akış kapalı ya da bütçesi dolmuş anahtar reddedilir;
anahtarın bütçesi LiteLLM bilgisinden okunur."""
import base64
import json
from dataclasses import replace

import httpx
import pytest

from hisar_core.errors import AppError
from modules.inference.adapters.omni_stream import OmniSpeechStream, parse_event
from modules.inference.domain.catalog import parse
from modules.voice.adapters.engines import build_engines
from modules.voice.contract import SpeechRequest
from modules.voice.domain.watermark import tenant_code
from modules.voice.services.speakers import SpeakerSync
from modules.voice.services.speech_service import SpeechService, rechunk
from tests.contracts.voice.fakes import FakeObjects, FakeRegistry, FakeSynthesisLog, FakeWatermarker
from tests.modules.voice.test_engines import Gateway
from tests.modules.voice.test_library_use import IVR, RAW, Library, Limits, T
from tests.modules.voice.test_speech_api import VOICES


def _sse(*events: dict) -> str:
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)


def _delta(data: bytes) -> dict:
    return {"type": "speech.audio.delta", "audio": base64.b64encode(data).decode()}


def test_sse_lines_are_decoded():
    assert parse_event("data: " + json.dumps(_delta(b"\x01\x02"))) == b"\x01\x02"
    assert parse_event('data: {"type": "speech.audio.done"}') == b""
    assert parse_event("event: speech.audio.delta") is None
    assert parse_event("data: bozuk") is None
    assert parse_event('data: {"type": "speech.audio.delta", "audio": "@@@"}') is None


async def test_stream_posts_to_the_model_and_yields_pcm_until_done():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"], seen["body"] = str(request.url), json.loads(request.content)
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, text=_sse(_delta(b"ab"), _delta(b"cd"), {"type": "speech.audio.done"},
                                             _delta(b"zz")), headers={"content-type": "text/event-stream"})
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    parts = [p async for p in OmniSpeechStream(http, "http://gpu-server:8007", "hisar-voxcpm2", "v" * 64)
             .stream("Merhaba", "hp")]
    assert parts == [b"ab", b"cd"] and seen["auth"] == "Bearer " + "v" * 64        # SG F0.4: vLLM anahtarı
    assert seen["url"] == "http://gpu-server:8007/v1/audio/speech"
    assert seen["body"] == {"model": "hisar-voxcpm2", "input": "Merhaba", "voice": "hp", "response_format": "pcm",
                            "stream": True}


async def test_stream_error_is_speech_unavailable():
    http = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    with pytest.raises(AppError) as e:
        [p async for p in OmniSpeechStream(http, "http://x", "m").stream("a", "b")]
    assert e.value.code == "speech_unavailable"


async def _gen(*parts: bytes):
    for p in parts:
        yield p


async def test_rechunk_first_short_then_longer_on_sample_boundaries():
    rate = 1000                                   # ilk 0,2 sn = 400 bayt, sonra 0,5 sn = 1000 bayt
    out = [len(c) async for c in rechunk(_gen(b"x" * 301, b"y" * 1500, b"z" * 3), rate)]
    assert out == [400, 1000, 404]               # kalan 404 bayt (çift), tek bayt atılır


class Streamer:
    rate = 1000

    def __init__(self, *parts: bytes):
        self.parts, self.calls = parts, []

    async def stream(self, text, voice, speed=None):
        self.calls.append((text, voice))
        for p in self.parts:
            yield p


def _service(streamer):
    wm, log = FakeWatermarker(), FakeSynthesisLog()
    svc = SpeechService(*build_engines(parse(RAW, "vllm"), Gateway()), VOICES, Limits(), None, Library(),
                        SpeakerSync(FakeRegistry(), FakeObjects()), wm, log, streamer)
    return svc, wm, log


async def test_stream_watermarks_each_part_and_records_after_the_last():
    streamer = Streamer(b"a" * 400, b"b" * 1200)
    svc, wm, log = _service(streamer)
    audio = await svc.synthesize_stream(IVR, SpeechRequest("15 TL", response_format="pcm"))
    assert audio.media_type == "audio/pcm"
    got = []
    async for part in audio.chunks:
        got.append(len(part))
        if len(got) == 1:
            assert log.rows == []                 # ilk parça kayıttan önce gelir
    assert got == [400, 1000, 200]
    assert [(len(a), c, f) for a, c, f in wm.embedded] == [(400, tenant_code(T), "pcm@1000"),
                                                           (1000, tenant_code(T), "pcm@1000"),
                                                           (200, tenant_code(T), "pcm@1000")]
    [(tenant, row, _)] = log.rows
    assert (tenant, row.chars, row.duration_ms) == (T, 5, 800)
    assert streamer.calls[0][0] == "on beş lira"                           # Türkçe okunuş modele gider


async def test_stream_rejects_non_pcm_missing_streamer_and_exhausted_budget():
    svc, _, _ = _service(Streamer())
    with pytest.raises(AppError) as e:
        await svc.synthesize_stream(IVR, SpeechRequest("a", response_format="wav"))
    assert e.value.code == "validation_error"
    with pytest.raises(AppError) as e:
        await svc.synthesize_stream(replace(IVR, budget_exhausted=True), SpeechRequest("a", response_format="pcm"))
    assert e.value.code == "budget_exceeded"
    svc, _, _ = _service(None)
    with pytest.raises(AppError) as e:
        await svc.synthesize_stream(IVR, SpeechRequest("a", response_format="pcm"))
    assert e.value.code == "streaming_unavailable"


async def test_key_budget_is_read_from_litellm_key_info():
    from uuid import uuid4

    from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
    tenant = uuid4()

    class Guard:
        async def binding(self, tenant_id):
            return ("active", "team-1")

    def info(spend, budget):
        def handler(request):
            return httpx.Response(200, json={"info": {"team_id": "team-1", "metadata": {"tenant_id": str(tenant)},
                                                      "spend": spend, "max_budget": budget}})
        return httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://litellm")
    assert (await LiteLLMApiKeys(info(5.0, 5.0), Guard()).authenticate("sk")).budget_exhausted is True
    assert (await LiteLLMApiKeys(info(1.0, 5.0), Guard()).authenticate("sk")).budget_exhausted is False
    assert (await LiteLLMApiKeys(info(9.0, None), Guard()).authenticate("sk")).budget_exhausted is False
