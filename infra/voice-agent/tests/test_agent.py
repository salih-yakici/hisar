"""voice-agent: bilet (tek kullanım, bozuk bilet), kurum sınırı, Hisar istemcileri (anahtar, kanal işareti, SSE,
hata kodu), bağlamın OpenAI biçimine çevrilmesi, istatistik özeti, hattın kurulması."""
import json

import httpx
import pytest

from agent.clients import HisarClient, HisarError
from agent.config import Settings
from agent.services import CallStats, HisarAgent, HisarSTT, HisarTTS, wire
from agent.session import TicketError, acquire_slot, build_pipeline, parse_ticket, release_slot, take_ticket

TICKET = {"tenant_id": "t1", "assistant": "destek", "key": "sk-portal", "max_concurrent": 1,
          "voice": {"voice": "ebru", "greeting": "Merhaba", "interruptions": False, "silence_s": 3,
                    "max_minutes": 99, "handoff": "Aktarıyorum"}}


class FakeRedis:
    def __init__(self):
        self.data, self.ttl = {}, {}

    async def getdel(self, key):
        return self.data.pop(key, None)

    async def incr(self, key):
        self.data[key] = int(self.data.get(key, 0)) + 1
        return self.data[key]

    async def decr(self, key):
        self.data[key] = int(self.data.get(key, 0)) - 1
        return self.data[key]

    async def expire(self, key, seconds):
        self.ttl[key] = seconds


async def test_ticket_is_single_use_and_clamped():
    r = FakeRedis()
    r.data["vt:abc"] = json.dumps(TICKET)
    t = await take_ticket(r, "abc")
    assert (t.assistant, t.voice, t.interruptions, t.silence_s, t.max_minutes) == ("destek", "ebru", False, 5, 30)
    with pytest.raises(TicketError):
        await take_ticket(r, "abc")                         # kullanıldı
    for bad in ("", "x" * 200):
        with pytest.raises(TicketError):
            await take_ticket(r, bad)
    with pytest.raises(TicketError):
        parse_ticket(b"{bozuk")


async def test_tenant_concurrency_slot():
    r, t = FakeRedis(), parse_ticket(json.dumps(TICKET))
    assert await acquire_slot(r, t) and not await acquire_slot(r, t)
    assert r.data["vc:t1"] == 1 and r.ttl["vc:t1"] == 30 * 60 + 120
    await release_slot(r, t)
    assert r.data["vc:t1"] == 0


def _client(handler):
    return HisarClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "http://voice", "http://agent", "sk")


async def test_clients_send_key_channel_and_parse_stream():
    seen = []

    def handler(request: httpx.Request):
        seen.append((request.url.path, request.headers["authorization"], request.content))
        if request.url.path == "/v1/audio/transcriptions":
            return httpx.Response(200, json={"text": " merhaba "})
        if request.url.path == "/v1/audio/speech":
            return httpx.Response(200, content=b"\x00\x01")
        if request.url.path == "/v1/chat/completions":
            body = "\n".join(["data: " + json.dumps({"choices": [{"delta": {"content": p}}]}) for p in ("Mer", "haba")]
                             + ["data: [DONE]"])
            return httpx.Response(200, text=body)
        return httpx.Response(204)
    c = _client(handler)
    assert await c.transcribe(b"RIFF") == "merhaba"
    assert await c.speak("Selam", "ebru") == b"\x00\x01"
    assert [d async for d in c.chat("destek", [{"role": "user", "content": "selam"}])] == ["Mer", "haba"]
    await c.record_call({"turns": 1})
    assert all(auth == "Bearer sk" for _, auth, _ in seen)
    chat_body = json.loads(seen[2][2])
    assert chat_body["metadata"] == {"hisar_channel": "voice"} and chat_body["model"] == "assistant:destek" and chat_body["stream"]
    assert json.loads(seen[1][2])["response_format"] == "pcm" and seen[3][0] == "/internal/voice/calls"


async def test_client_errors_carry_codes():
    c = _client(lambda r: httpx.Response(429, json={"error": {"code": "budget_exceeded"}}))
    with pytest.raises(HisarError) as err:
        await c.speak("x", "ebru")
    assert err.value.code == "budget_exceeded"
    c = _client(lambda r: httpx.Response(200, text='data: {"error": {"code": "content_blocked"}}'))
    with pytest.raises(HisarError, match="content_blocked"):
        [d async for d in c.chat("destek", [])]


def test_context_is_wired_as_text_with_handoff_first():
    out = wire([{"role": "developer", "content": "Kısa ol"}, {"role": "user", "content": [{"type": "text",
                "text": "Fatura"}, {"type": "image_url"}]}, {"role": "tool", "content": "x"},
                {"role": "assistant", "content": "  "}], "Aktarıyorum")
    assert out[0]["role"] == "system" and "Aktarıyorum" in out[0]["content"]
    assert out[1:] == [{"role": "system", "content": "Kısa ol"}, {"role": "user", "content": "Fatura"}]


def test_stats_summary():
    s = CallStats(stt=[100, 300], llm=[400], tts=[], errors=["a"] * 7)
    assert s.summary() == {"turns": 1, "stt": {"avg_ms": 200, "max_ms": 300}, "llm": {"avg_ms": 400, "max_ms": 400},
                           "tts": {"avg_ms": None, "max_ms": None}, "errors": ["a"] * 5}


def test_pipeline_is_built_from_pipecat_parts():
    from pipecat.processors.frame_processor import FrameProcessor

    class Transport:
        def input(self):
            return FrameProcessor()

        def output(self):
            return FrameProcessor()
    c = _client(lambda r: httpx.Response(204))
    pipeline, user_agg = build_pipeline(Transport(), parse_ticket(json.dumps(TICKET)), c, CallStats(), Settings())
    kinds = [type(p).__name__ for p in pipeline.processors]
    assert {"HisarSTT", "HisarAgent", "HisarTTS"} <= set(kinds) and user_agg is not None
    assert isinstance(next(p for p in pipeline.processors if isinstance(p, HisarTTS)).sample_rate, int)
    assert HisarSTT and HisarAgent


def test_redis_acl_allows_the_commands_redis_py_sends():
    """redis-py `incr` / `decr` sunucuya INCRBY / DECRBY gönderir; sahte Redis bunu yakalamaz — compose'daki ACL'e bak."""
    from pathlib import Path
    compose = (Path(__file__).resolve().parents[2] / "compose.yml").read_text()
    acl = next(line for line in compose.splitlines() if '"~vt:*" "~vc:*"' in line and "voiceagent" in line)
    rules = compose.split(acl, 1)[1].splitlines()[1]
    assert {"+getdel", "+incrby", "+decrby", "+expire"} <= set(rules.split())


def test_library_content_logs_are_filtered():
    """Pipecat'in DEBUG / INFO satırları (konuşma metni) yazılmaz; bizim içeriksiz INFO satırlarımız yazılır."""
    from loguru import logger

    import agent
    seen = []
    sink = logger.add(seen.append, filter=agent.LOG_FILTER, level="DEBUG", format="{message}")
    try:
        logger.patch(lambda r: r.update(name="pipecat.services.tts_service")).debug("Generating TTS [Merhaba]")
        logger.patch(lambda r: r.update(name="pipecat.pipeline.worker")).info("bilgi")
        logger.patch(lambda r: r.update(name="pipecat.pipeline.worker")).warning("uyarı")
        logger.patch(lambda r: r.update(name="agent.main")).info("voice.call_ended")
    finally:
        logger.remove(sink)
    assert [m.strip() for m in seen] == ["uyarı", "voice.call_ended"]


def test_services_initialise_pipecat_settings():
    """Pipecat her görüşmede ayarları denetler; eksik alan ERROR yazar (alarm gürültüsü). Hepsi açıkça verilir."""
    from loguru import logger
    seen = []
    sink = logger.add(seen.append, level="ERROR")
    try:
        c = _client(lambda r: httpx.Response(204))
        for s in (HisarSTT(c, CallStats()), HisarTTS(c, "ebru", CallStats())):
            s._settings.validate_complete()
    finally:
        logger.remove(sink)
    assert seen == []
