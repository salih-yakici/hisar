"""voice-agent: bilet (tek kullanım, bozuk bilet), kurum sınırı, Hisar istemcileri (anahtar, kanal işareti, SSE,
hata kodu), bağlamın OpenAI biçimine çevrilmesi, istatistik özeti, hattın kurulması, turlar ve konuşma ölçüleri
(Pipecat olayları ve gözlemcileri), kaydın yeniden denenmesi."""
import asyncio
import json
import uuid
from dataclasses import replace

import httpx
import pytest

from agent.clients import HisarClient, HisarError
from agent.config import Settings
from agent.services import CallStats, HisarAgent, HisarSTT, HisarTTS, wire
from agent.session import (
    TicketError,
    acquire_slot,
    build_pipeline,
    finish_call,
    observers,
    parse_ticket,
    record,
    release_slot,
    take_ticket,
)

TICKET = {"tenant_id": "t1", "assistant": "destek", "key": "sk-portal", "max_concurrent": 1,
          "voice": {"voice": "ebru", "greeting": "Merhaba", "interruptions": False, "silence_s": 3,
                    "max_minutes": 99, "handoff": "Aktarıyorum", "checklist": ["Kimlik soruldu mu?", 3]}}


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


def test_ticket_without_a_voice_uses_the_default_voice_id():
    """Bilette ses yoksa katalogun varsayılan sesi (DZ6: `default`)."""
    voice = {k: v for k, v in TICKET["voice"].items() if k != "voice"}
    assert parse_ticket(json.dumps({**TICKET, "voice": voice})).voice == "default"


async def test_ticket_is_single_use_and_clamped():
    r = FakeRedis()
    r.data["vt:abc"] = json.dumps(TICKET)
    t = await take_ticket(r, "abc")
    assert (t.assistant, t.voice, t.interruptions, t.silence_s, t.max_minutes) == ("destek", "ebru", False, 5, 30)
    assert t.checklist == ("Kimlik soruldu mu?",)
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


async def test_client_carries_tenant_message_only_when_flagged():
    """KYR: `details`'te `{field: "message", issue: "tenant"}` varsa ileti kurumun metnidir; işaretsiz ileti taşınmaz."""
    flagged = {"code": "content_blocked", "message": "Bu konuda yardımcı olamıyorum.",
               "details": [{"field": "rule", "issue": "word"}, {"field": "message", "issue": "tenant"}]}
    c = _client(lambda r: httpx.Response(200, text="data: " + json.dumps({"error": flagged})))
    with pytest.raises(HisarError) as err:
        [d async for d in c.chat("destek", [])]
    assert (err.value.code, err.value.tenant, err.value.message) == ("content_blocked", True,
                                                                     "Bu konuda yardımcı olamıyorum.")
    c = _client(lambda r: httpx.Response(400, json={"error": flagged}))
    with pytest.raises(HisarError) as err:
        [d async for d in c.chat("destek", [])]
    assert err.value.tenant and err.value.message == "Bu konuda yardımcı olamıyorum."
    plain = {"code": "content_blocked", "message": "İçerik engellendi", "details": [{"field": "rule", "issue": "word"}]}
    c = _client(lambda r: httpx.Response(200, text="data: " + json.dumps({"error": plain})))
    with pytest.raises(HisarError) as err:
        [d async for d in c.chat("destek", [])]
    assert (err.value.tenant, err.value.message) == (False, "")


def test_context_is_wired_as_text_with_handoff_first():
    out = wire([{"role": "developer", "content": "Kısa ol"}, {"role": "user", "content": [{"type": "text",
                "text": "Fatura"}, {"type": "image_url"}]}, {"role": "tool", "content": "x"},
                {"role": "assistant", "content": "  "}], "Aktarıyorum")
    assert out[0]["role"] == "system" and "Aktarıyorum" in out[0]["content"]
    assert out[1:] == [{"role": "system", "content": "Kısa ol"}, {"role": "user", "content": "Fatura"}]


def test_stats_summary():
    s = CallStats(stt=[100, 300], llm=[400], tts=[], errors=["stt:a"] * 25, latency=[900, 1100, 3000])
    s.speech("user", 10.0, 12.5)
    s.speech("bot", None, 20.0)
    s.turn("assistant", "Merhaba")
    s.turn("user", "  ")
    s.turn("assistant", "Yarıda", interrupted=True)
    out = s.summary()
    assert {k: out[k] for k in ("turns", "stt", "llm", "tts", "interruptions", "talk", "latency")} == {
        "turns": 1, "stt": {"avg_ms": 200, "max_ms": 300, "total_ms": 400, "count": 2},
        "llm": {"avg_ms": 400, "max_ms": 400, "total_ms": 400, "count": 1},
        "tts": {"avg_ms": None, "max_ms": None, "total_ms": None, "count": 0}, "interruptions": 1, "talk": {"user_s": 2.5, "bot_s": 0.0},
        "latency": {"avg_ms": 1667, "p95_ms": 3000}}
    assert out["errors"] == ["stt:a"] * 20
    assert [(t["role"], t["text"], t["interrupted"]) for t in out["transcript"]] == [
        ("assistant", "Merhaba", False), ("assistant", "Yarıda", True)]
    assert all(isinstance(t["at_ms"], int) and t["at_ms"] >= 0 for t in out["transcript"])


def _pipeline():
    from pipecat.processors.frame_processor import FrameProcessor

    class Transport:
        def input(self):
            return FrameProcessor()

        def output(self):
            return FrameProcessor()
    c = _client(lambda r: httpx.Response(204))
    stats = CallStats()
    pipeline, user_agg, _agent = build_pipeline(Transport(), parse_ticket(json.dumps(TICKET)), c, stats, Settings())
    kinds = [type(p).__name__ for p in pipeline.processors]
    return pipeline, user_agg, stats, kinds


def test_pipeline_is_built_from_pipecat_parts():
    pipeline, user_agg, _, kinds = _pipeline()
    assert {"HisarSTT", "HisarAgent", "HisarTTS"} <= set(kinds) and user_agg is not None
    assert isinstance(next(p for p in pipeline.processors if isinstance(p, HisarTTS)).sample_rate, int)
    # KV: VAD birleştiricide değil, Pipecat'in VADProcessor'ında; doğrulama kapalıyken kapı hatta yok
    assert kinds.index("VADProcessor") + 1 == kinds.index("HisarSTT") and "SpeakerGate" not in kinds
    assert user_agg._vad_controller is None


def test_speaker_gate_sits_between_vad_and_stt_when_enabled():
    from pipecat.processors.frame_processor import FrameProcessor

    from agent.speaker_model import SpeakerStats

    class Transport:
        def input(self):
            return FrameProcessor()

        def output(self):
            return FrameProcessor()

    class Model:
        dim = 4

        def embed(self, samples, rate):
            return [1.0, 0.0, 0.0, 0.0]
    raw = {**TICKET, "speaker": {"threshold": 0.3, "enroll_ms": 3000, "window_ms": 800, "min_ms": 400,
                                 "reject_streak": 4}}
    ticket, c = parse_ticket(json.dumps(raw)), _client(lambda r: httpx.Response(204))
    pipeline, *_ = build_pipeline(Transport(), ticket, c, CallStats(), Settings(), Model(), SpeakerStats())
    kinds = [type(p).__name__ for p in pipeline.processors]
    assert kinds[kinds.index("VADProcessor"):kinds.index("HisarSTT") + 1] == ["VADProcessor", "SpeakerGate", "HisarSTT"]
    pipeline, *_ = build_pipeline(Transport(), ticket, c, CallStats(), Settings(), None, None)   # model yok
    assert "SpeakerGate" not in [type(p).__name__ for p in pipeline.processors]



async def test_turns_come_from_pipecat_turn_events():
    from types import SimpleNamespace

    from pipecat.processors.aggregators.llm_response_universal import LLMAssistantAggregator
    pipeline, user_agg, stats, _ = _pipeline()
    assistant_agg = next(p for p in pipeline.processors if isinstance(p, LLMAssistantAggregator))
    await user_agg._call_event_handler("on_user_turn_stopped", None,
                                       SimpleNamespace(content="İzin kaç gün?", timestamp="", user_id=None))
    await assistant_agg._call_event_handler("on_assistant_turn_stopped",
                                            SimpleNamespace(content="On dört", interrupted=True, timestamp=""))
    await asyncio.sleep(0.01)                   # Pipecat olay işleyicileri görev olarak koşar
    assert [(t["role"], t["text"], t["interrupted"]) for t in stats.transcript] == [
        ("user", "İzin kaç gün?", False), ("assistant", "On dört", True)]
    assert stats.interruptions == 1


async def test_latency_and_talk_come_from_pipecat_observers():
    """Test 5 (GA): bekleme kırılım olayının ölçtüğü aralıktan (`total_secs`); `on_latency_measured` yazmaz."""
    from pipecat.observers.speaking_observer import SpeechEvent, SpeechEventKind
    from pipecat.observers.user_bot_latency_observer import LatencyBreakdown, MeasuredFrom
    stats = CallStats()
    latency, speaking = observers(stats)
    await latency._call_event_handler("on_latency_measured", 9.9)
    await latency._call_event_handler("on_latency_breakdown", LatencyBreakdown(
        measured_from=MeasuredFrom.USER_SILENCE, total_secs=1.25))
    await speaking._call_event_handler("on_speech_event", SpeechEvent(
        kind=SpeechEventKind.USER_SPEECH_STOPPED, timestamp=14.0, started_at=10.0))
    await speaking._call_event_handler("on_speech_event", SpeechEvent(
        kind=SpeechEventKind.BOT_SPEECH_STOPPED, timestamp=20.0, started_at=17.5))
    await speaking._call_event_handler("on_speech_event", SpeechEvent(
        kind=SpeechEventKind.INTERRUPTION, timestamp=21.0))
    await asyncio.sleep(0.01)
    assert stats.latency == [1250.0] and stats.talk == {"user": 4.0, "bot": 2.5}


async def test_latency_breakdown_comes_from_pipecat_and_averages_per_answer():
    from pipecat.observers.user_bot_latency_observer import (
        LatencyBreakdown,
        LatencyContribution,
        LatencyOwnerKind,
        MeasuredFrom,
    )

    def part(key, secs):
        return LatencyContribution(key=key, label=key, owner="x", owner_kind=LatencyOwnerKind.SERVICE,
                                   start_time=0.0, duration_secs=secs)
    stats = CallStats()
    latency, _ = observers(stats)
    await latency._call_event_handler("on_latency_breakdown", LatencyBreakdown(measured_from=MeasuredFrom.USER_SILENCE,
        contributions=[part("endpointing_wait", 0.3), part("sentence_aggregation", 0.6), part("pipeline", 0.1)]))
    await latency._call_event_handler("on_latency_breakdown", LatencyBreakdown(measured_from=MeasuredFrom.USER_SILENCE,
        contributions=[part("endpointing_wait", 0.3), part("bilinmeyen", 9.0)]))
    await latency._call_event_handler("on_latency_breakdown", LatencyBreakdown(          # karşılama sayılmaz
        measured_from=MeasuredFrom.CLIENT_CONNECTED, contributions=[part("speech_synthesis", 5.0)]))
    await asyncio.sleep(0.01)
    # Test 7 (GA): bilinmeyen parça "Diğer"e — ikinci cevapta 9 sn pipeline'a; ortalama (0,1 + 9,0) / 2
    assert stats.summary()["latency_parts"] == {"endpointing_wait": 300, "sentence_aggregation": 300, "pipeline": 4550}
    assert CallStats().summary()["latency_parts"] == {}


async def test_waiting_and_breakdown_come_from_the_same_answers():
    """Testler 6 ve 7 (GA): karşılama (CLIENT_CONNECTED) ve kaynağı olmayan kırılım ne beklemeye ne kırılıma girer;
    bilinmeyen anahtarlı cevapta bekleme `total_secs`, kırılımın toplamı beklemeyle aynı."""
    from pipecat.observers.user_bot_latency_observer import (
        LatencyBreakdown,
        LatencyContribution,
        LatencyOwnerKind,
        MeasuredFrom,
    )

    def part(key, secs):
        return LatencyContribution(key=key, label=key, owner="x", owner_kind=LatencyOwnerKind.SERVICE,
                                   start_time=0.0, duration_secs=secs)
    stats = CallStats()
    latency, _ = observers(stats)
    await latency._call_event_handler("on_latency_breakdown", LatencyBreakdown(
        measured_from=MeasuredFrom.CLIENT_CONNECTED, total_secs=18.5, contributions=[part("speech_synthesis", 18.5)]))
    await latency._call_event_handler("on_latency_breakdown", LatencyBreakdown(
        measured_from=None, total_secs=4.0, contributions=[part("transcription", 4.0)]))
    await latency._call_event_handler("on_latency_breakdown", LatencyBreakdown(
        measured_from=MeasuredFrom.USER_SILENCE, total_secs=1.5,
        contributions=[part("endpointing_wait", 0.25), part("first_request", 0.5), part("speech_synthesis", 0.75)]))
    await asyncio.sleep(0.01)
    summary = stats.summary()
    assert stats.latency == [1500.0] and summary["latency"]["avg_ms"] == 1500
    assert summary["latency_parts"] == {"endpointing_wait": 250, "pipeline": 500, "speech_synthesis": 750}
    assert sum(summary["latency_parts"].values()) == summary["latency"]["avg_ms"]


async def test_record_retries_transient_errors_only():
    calls = []

    def answer(status):
        def handler(request):
            calls.append(status)
            return httpx.Response(status, json={"error": {"code": "x"}})
        return handler
    assert await record(_client(answer(503)), {"a": 1}, delay_s=0) is False and len(calls) == 3
    calls.clear()
    assert await record(_client(answer(422)), {"a": 1}, delay_s=0) is False and len(calls) == 1
    calls.clear()
    assert await record(_client(answer(204)), {"a": 1}, delay_s=0) is True and calls == [204]


@pytest.mark.parametrize("channel", ["browser", "phone"])
async def test_call_id_is_set_at_the_start_and_repeated_on_retry(monkeypatch, channel):
    """CY2 K2: kimlik görüşme başında üretilir; yinelenen kayıt aynısını yollar, ayrı görüşme ayrı kimlik taşır."""
    async def no_wait(_seconds):
        return None
    monkeypatch.setattr("agent.session.asyncio.sleep", no_wait)
    sent = []

    def handler(request: httpx.Request):
        sent.append(json.loads(request.content)["call_id"])
        return httpx.Response(503 if len(sent) < 3 else 204, json={"error": {"code": "x"}})
    ticket = replace(parse_ticket(json.dumps(TICKET)), channel=channel)
    stats = CallStats()
    await finish_call(_client(handler), ticket, stats, None, 0.0, "client_left")
    assert sent == [stats.call_id] * 3 and str(uuid.UUID(stats.call_id)) == stats.call_id
    await finish_call(_client(handler), ticket, CallStats(), None, 0.0, "client_left")
    assert len(sent) == 4 and sent[3] != stats.call_id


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


def test_log_lines_are_json_without_local_values():
    """DZ1 B4: satır JSON, seviye record.level.name'de (Alloy etiketi); hata izinde yerel değişken değeri yok (§7.7)."""
    import io
    import json

    from loguru import logger

    import agent
    out = io.StringIO()
    sink = logger.add(out, **agent.SINK_OPTIONS)
    try:
        try:
            gizli_metin = "kisinin-sozu-123"           # diagnose açık olsaydı izde değeriyle görünürdü
            raise ValueError(len(gizli_metin))
        except ValueError:
            logger.patch(lambda r: r.update(name="agent.main")).exception("voice.call_failed")
    finally:
        logger.remove(sink)
    record = json.loads(out.getvalue().splitlines()[0])
    assert record["record"]["level"]["name"] == "ERROR" and record["record"]["message"] == "voice.call_failed"
    assert "kisinin-sozu-123" not in out.getvalue()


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


async def test_client_streams_speech_on_sample_boundaries():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/audio/speech" and b'"stream":true' in request.content.replace(b" ", b"")
        return httpx.Response(200, stream=httpx.ByteStream(b"\x01\x02\x03\x04\x05"))
    c = HisarClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "http://voice", "http://agent", "k")
    parts = [p async for p in c.speak_stream("Selam", "ebru")]
    assert b"".join(parts) == b"\x01\x02\x03\x04" and all(len(p) % 2 == 0 for p in parts)


class StreamingClient:
    def __init__(self, parts, stream=True):
        self.parts, self.stream_ok, self.calls = parts, stream, []

    async def speak_stream(self, text, voice):
        self.calls.append(("stream", text))
        if not self.stream_ok:
            raise HisarError("streaming_unavailable", 409)
        for p in self.parts:
            yield p

    async def speak(self, text, voice):
        self.calls.append(("speak", text))
        return b"".join(self.parts)


async def test_tts_plays_parts_as_they_come_and_times_only_the_first_of_each_answer():
    from pipecat.frames.frames import LLMFullResponseStartFrame, TTSAudioRawFrame
    from pipecat.processors.frame_processor import FrameDirection
    stats = CallStats()
    tts = HisarTTS(StreamingClient([b"\x00\x00" * 10, b"\x01\x00" * 10]), "ebru", stats)
    frames = [f async for f in tts.run_tts("Bir.", "c1")]
    assert [len(f.audio) for f in frames if isinstance(f, TTSAudioRawFrame)] == [20, 20]
    [f async for f in tts.run_tts("İki.", "c1")]                 # aynı cevabın ikinci cümlesi
    assert len(stats.tts) == 1 and len(stats.tts_total) == 2
    await tts.process_frame(LLMFullResponseStartFrame(), FrameDirection.DOWNSTREAM)
    [f async for f in tts.run_tts("Yeni cevap.", "c2")]
    assert len(stats.tts) == 2 and len(stats.tts_total) == 3


async def test_tts_falls_back_to_whole_audio_when_streaming_is_off():
    from pipecat.frames.frames import TTSAudioRawFrame
    client = StreamingClient([b"\x00\x00" * 4], stream=False)
    tts = HisarTTS(client, "ebru", CallStats())
    frames = [f async for f in tts.run_tts("Bir.", "c1")]
    [f async for f in tts.run_tts("İki.", "c1")]
    assert [type(f) for f in frames] == [TTSAudioRawFrame]
    assert client.calls == [("stream", "Bir."), ("speak", "Bir."), ("speak", "İki.")]    # bir kez dener


async def test_client_yields_tool_started_say_between_text():
    """Bekleme ifadeleri (göç 0096): akıştaki araç başladı olayı ara cümle olarak gelir; durum satırı ses için değil."""
    def handler(request: httpx.Request):
        chunks = [{"choices": [{"delta": {}}], "hisar": {"type": "step_started", "kind": "documents",
                                                        "status": "Belgelerde arıyor", "say": "Belgelere bakıyorum."}},
                  {"choices": [{"delta": {}}], "hisar": {"type": "step", "tool": "search_documents", "ok": True}},
                  {"choices": [{"delta": {}}], "hisar": {"type": "step_started", "kind": "general", "say": " "}},
                  {"choices": [{"delta": {"content": "On dört gün."}}]},
                  {"choices": [{"delta": {}, "finish_reason": "stop"}], "usage": {"total_tokens": 9},
                   "metadata": {"answer": "On dört gün.", "sources": [{"n": 1, "filename": "izin.md"}],
                                "steps": [{"tool": "search_documents", "ok": True, "output": "x" * 5000}],
                                "context": {"summary": {"text": "gizli"}}}}]
        return httpx.Response(200, text="\n".join("data: " + json.dumps(c) for c in chunks) + "\ndata: [DONE]")
    from agent.clients import RunDone, RunStep, ToolStarted
    out = [x async for x in _client(handler).chat("destek", [])]
    assert out[:3] == [ToolStarted("Belgelere bakıyorum."), RunStep({"tool": "search_documents", "ok": True}),
                       "On dört gün."]
    done = out[3]
    assert isinstance(done, RunDone) and len(out) == 4
    assert done.reply["answer"] == "On dört gün." and done.reply["sources"][0]["filename"] == "izin.md"
    assert len(done.reply["steps"][0]["output"]) == 4000 and "context" not in done.reply   # özet gitmez
    assert done.reply["usage"] == {"total_tokens": 9}


def test_ticket_carries_wait_phrases_and_flags():
    t = parse_ticket(json.dumps(TICKET))
    assert t.filler and t.silence_check and (t.waiting, t.silence, t.farewell) == ((), (), ())   # eski bilet
    assert t.filler_after_s == 2.0
    t = parse_ticket(json.dumps({**TICKET, "voice": {**TICKET["voice"], "filler": False, "silence_check": False,
                                                         "filler_after_s": 30},
                                 "wait": {"waiting": ["Bir saniye."], "silence": ["Orada mısınız?", " ", 3],
                                          "farewell": ["İyi günler."]}}))
    assert (t.filler, t.silence_check, t.filler_after_s) == (False, False, 10.0)     # üst sınıra kırpılır
    assert (t.waiting, t.silence, t.farewell) == (("Bir saniye.",), ("Orada mısınız?",), ("İyi günler.",))


class ScriptedChat:
    def __init__(self, items, delay=0.0):
        self.items, self.delay = items, delay

    async def chat(self, assistant, messages):
        for item in self.items:
            await asyncio.sleep(self.delay)
            yield item


async def _answer(agent):
    from pipecat.frames.frames import LLMContextFrame
    from pipecat.processors.aggregators.llm_context import LLMContext
    from pipecat.processors.frame_processor import FrameDirection
    pushed = []

    async def push(frame, direction=FrameDirection.DOWNSTREAM):
        pushed.append(frame)
    agent.push_frame = push
    agent.start_ttfb_metrics = agent.stop_ttfb_metrics = lambda *a, **k: asyncio.sleep(0)
    await agent.process_frame(LLMContextFrame(LLMContext([{"role": "user", "content": "izin?"}])),
                              FrameDirection.DOWNSTREAM)
    return pushed


async def test_filler_is_spoken_once_on_tool_start_and_never_after_text():
    from pipecat.frames.frames import LLMTextFrame, TTSSpeakFrame

    from agent.clients import ToolStarted
    from agent.services import Fillers
    stats = CallStats()
    agent = HisarAgent(ScriptedChat([ToolStarted("Belgelere bakıyorum."), ToolStarted("Hesaplıyorum."), "On dört.",
                                     ToolStarted("Geç.")]), "destek", stats, fillers=Fillers(("Bir saniye.",), 5, 0))
    pushed = await _answer(agent)
    spoken = [f.text for f in pushed if isinstance(f, TTSSpeakFrame)]
    assert spoken == ["Belgelere bakıyorum."] and stats.fillers == 1
    assert [f.text for f in pushed if isinstance(f, LLMTextFrame)] == ["On dört."]
    # ara cümle kapalı: hiç söylenmez
    pushed = await _answer(HisarAgent(ScriptedChat([ToolStarted("x"), "Cevap."]), "destek", CallStats()))
    assert not [f for f in pushed if isinstance(f, TTSSpeakFrame)]


async def test_tool_filler_waits_for_the_assistant_delay_and_drops_on_a_quick_answer():
    from pipecat.frames.frames import TTSSpeakFrame

    from agent.clients import ToolStarted
    from agent.services import Fillers

    def chat(delay):
        return ScriptedChat([ToolStarted("Belgelere bakıyorum."), "Cevap."], delay=delay)
    quick = await _answer(HisarAgent(chat(0.0), "destek", CallStats(), fillers=Fillers((), 5, tool_after_s=0.05)))
    assert not [f for f in quick if isinstance(f, TTSSpeakFrame)]     # cevap gecikmeden geldi: söylenmez
    stats = CallStats()
    slow = await _answer(HisarAgent(chat(0.1), "destek", stats, fillers=Fillers((), 5, tool_after_s=0.05)))
    assert [f.text for f in slow if isinstance(f, TTSSpeakFrame)] == ["Belgelere bakıyorum."] and stats.fillers == 1


async def test_waiting_phrase_only_when_the_answer_is_late():
    from pipecat.frames.frames import TTSSpeakFrame

    from agent.services import Fillers
    fillers = Fillers(("Bir saniye, bakıyorum.", "Hemen bakıyorum."), after_s=0.02)
    late = await _answer(HisarAgent(ScriptedChat(["Cevap."], delay=0.08), "destek", CallStats(), fillers=fillers))
    assert [f.text for f in late if isinstance(f, TTSSpeakFrame)] == ["Bir saniye, bakıyorum."]
    quick = await _answer(HisarAgent(ScriptedChat(["Cevap."], delay=0.0), "destek", CallStats(), fillers=fillers))
    assert not [f for f in quick if isinstance(f, TTSSpeakFrame)]
    await asyncio.sleep(0.05)                       # zamanlayıcı iptal edildi: sonradan da söylenmez
    assert fillers.next_waiting() == "Hemen bakıyorum."


async def test_agent_sends_run_events_to_the_browser():
    """Çalışma paneli (Playground): koşu başı, adım, cevap sonu RTVI sunucu mesajıyla; hata da bildirilir."""
    from pipecat.processors.frameworks.rtvi import RTVIServerMessageFrame

    from agent.clients import RunDone, RunStep
    chat = ScriptedChat([RunStep({"tool": "search_documents", "ok": True}), "Cevap.", RunDone({"answer": "Cevap."})])
    pushed = await _answer(HisarAgent(chat, "destek", CallStats()))
    sent = [f.data for f in pushed if isinstance(f, RTVIServerMessageFrame)]
    assert sent == [{"type": "hisar-run", "event": "start"},
                    {"type": "hisar-run", "event": "step", "step": {"tool": "search_documents", "ok": True}},
                    {"type": "hisar-run", "event": "done", "reply": {"answer": "Cevap."}}]

    class Broken:
        async def chat(self, assistant, messages):
            raise HisarError("rate_limited", 429)
            yield ""
    pushed = await _answer(HisarAgent(Broken(), "destek", CallStats()))
    assert [f.data["event"] for f in pushed if isinstance(f, RTVIServerMessageFrame)] == ["start", "failed"]


def test_silence_asks_then_says_goodbye_and_closes():
    from agent.session import Silence
    t = parse_ticket(json.dumps({**TICKET, "wait": {"silence": ["Orada mısınız?"], "farewell": ["İyi günler."]}}))
    s = Silence(t)
    assert s.next() == ("Orada mısınız?", False)
    assert s.next() == ("İyi günler.", True)
    s.reset()
    assert s.next() == ("Orada mısınız?", False)                     # kullanıcı konuştu: yine önce sorulur
    off = parse_ticket(json.dumps({**TICKET, "voice": {**TICKET["voice"], "silence_check": False},
                                   "wait": {"silence": ["Orada mısınız?"], "farewell": ["İyi günler."]}}))
    assert Silence(off).next() == (None, True)                       # kapalı: eski davranış, doğrudan kapanır
    assert Silence(parse_ticket(json.dumps(TICKET))).next() == (None, True)     # cümle yok (eski portal)


def test_silence_is_not_counted_while_the_assistant_is_working():
    from agent.session import Silence
    s = Silence(parse_ticket(json.dumps({**TICKET, "wait": {"silence": ["Orada mısınız?"], "farewell": ["İyi günler."]}})))
    assert s.next(busy=True) == (None, False)                       # araç sürüyor: sorulmaz, kapanmaz
    assert s.next(busy=True) == (None, False)
    assert s.next() == ("Orada mısınız?", False)                     # iş bitti, yine sessiz: önce sorulur
    assert s.next(busy=True) == (None, False)
    assert s.next() == ("İyi günler.", True)


async def test_agent_is_busy_only_while_preparing_the_answer():
    seen = []

    class Watch(ScriptedChat):
        async def chat(self, assistant, messages):
            async for item in super().chat(assistant, messages):
                seen.append(agent.busy)
                yield item

    agent = HisarAgent(Watch(["Cevap."]), "destek", CallStats())
    assert agent.busy is False
    await _answer(agent)
    assert seen == [True] and agent.busy is False


async def test_org_token_renewed_from_portal_before_expiry_and_ends_with_session():
    """SG F2: görüşme belirteçten uzun; bilet yenileme yetkisi taşır, belirteç bitmeden portal'dan yenisi alınır."""
    from agent.clients import ORG_TOKEN_HEADER

    issued, seen, state, now = [], [], {"status": 200}, [0.0]

    def handler(request):
        if request.url.path == "/voice/agent/org-token":
            assert request.headers["x-hisar-service-token"] == "servis" and json.loads(request.content)["renew"] == "y"
            issued.append(f"belirtec-{len(issued) + 1}")
            if state["status"] != 200:
                return httpx.Response(401, json={"error": {"code": "not_authenticated"}})
            return httpx.Response(200, json={"token": issued[-1], "expires_in": 300})
        seen.append(request.headers.get(ORG_TOKEN_HEADER))
        return httpx.Response(204)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        c = HisarClient(http, "http://voice", "http://agent", "sk", "y", "http://portal", "servis",
                        clock=lambda: now[0])
        await c.record_call({})
        now[0] = 100
        await c.record_call({})
        assert issued == ["belirtec-1"] and seen == ["belirtec-1", "belirtec-1"]        # süresince önbellekte
        now[0] = 250                                                                     # 50 sn kaldı → yenilenir
        await c.record_call({})
        assert seen[-1] == "belirtec-2"
        state["status"], now[0] = 401, 600                                                # oturum kapandı → biter
        with pytest.raises(HisarError) as e:
            await c.record_call({})
        assert e.value.status == 401
        await HisarClient(http, "http://voice", "http://agent", "sk").record_call({})     # yetki yoksa başlık yok
        assert seen[-1] is None


async def test_outcome_schema_and_version_ride_the_ticket_into_the_call_record():
    """Görüşme sonucu (ADR-100): yayın sürümünün şeması ve sürüm biletten kayıt gövdesine aynen; yoksa gövdede yok."""
    sent = []

    def handler(request: httpx.Request):
        sent.append(json.loads(request.content))
        return httpx.Response(204)
    schema = {"enabled": True, "name": "Anket", "fields": [{"key": "puan", "type": "integer"}]}
    t = parse_ticket(json.dumps({**TICKET, "outcome": schema, "assistant_version": 4}))
    assert (t.outcome, t.assistant_version) == (schema, 4)
    await finish_call(_client(handler), t, CallStats(), None, 0.0, "hangup")
    assert sent[-1]["outcome"] == schema and sent[-1]["assistant_version"] == 4
    bare = parse_ticket(json.dumps({**TICKET, "outcome": "bozuk", "assistant_version": True}))
    assert (bare.outcome, bare.assistant_version) == (None, None)        # bozuk alan özelliği kapatır, bilet geçerli
    await finish_call(_client(handler), bare, CallStats(), None, 0.0, "hangup")
    assert "outcome" not in sent[-1] and "assistant_version" not in sent[-1]


async def test_blocked_turn_reads_the_tenant_message_as_is():
    """KYR Tasarım C: işaretli `content_blocked` → kurumun metni aynen okunur; işaretsiz → bugünkü cümle."""
    from pipecat.frames.frames import LLMTextFrame

    class Blocked:
        def __init__(self, err: HisarError) -> None:
            self.err = err

        async def chat(self, assistant, messages):
            raise self.err
            yield ""
    tenant = HisarError("content_blocked", 502, "Bu konuda yardımcı olamıyorum.", True)
    pushed = await _answer(HisarAgent(Blocked(tenant), "destek", CallStats()))
    assert [f.text for f in pushed if isinstance(f, LLMTextFrame)] == ["Bu konuda yardımcı olamıyorum."]
    for err in (HisarError("content_blocked", 502), HisarError("rate_limited", 429, "Kurum metni", True)):
        pushed = await _answer(HisarAgent(Blocked(err), "destek", CallStats()))
        assert [f.text for f in pushed if isinstance(f, LLMTextFrame)] == [
            "Şu an cevap veremiyorum, lütfen biraz sonra tekrar deneyin."]


async def test_general_chat_ticket_parses_with_the_general_slug_and_no_version():
    """GSA: genel sohbet bileti — `assistant` genel asistanın kısa adı, sürüm boş, ses kanalı varsayılanı (hazır ses,
    10 dk); cevap `assistant:general-assistant` model adıyla istenir, kayıt gövdesinde sürüm yok."""
    sent = []

    def handler(request: httpx.Request):
        sent.append((request.url.path, json.loads(request.content)))
        if request.url.path == "/v1/chat/completions":
            return httpx.Response(200, text="data: [DONE]")
        return httpx.Response(204)
    raw = {"tenant_id": "t1", "assistant": "general-assistant", "key": "sk-portal", "max_concurrent": 3,
           "voice": {"voice": "default", "greeting": "", "interruptions": True, "silence_s": 20, "max_minutes": 10,
                     "handoff": ""}, "wait": {}, "assistant_version": None}
    t = parse_ticket(json.dumps(raw))
    assert (t.assistant, t.assistant_version, t.outcome) == ("general-assistant", None, None)
    assert (t.voice, t.max_minutes, t.channel) == ("default", 10, "browser")
    c = _client(handler)
    assert [d async for d in c.chat(t.assistant, [{"role": "user", "content": "selam"}])] == []
    assert sent[-1][1]["model"] == "assistant:general-assistant"
    await finish_call(c, t, CallStats(), None, 0.0, "hangup")
    assert sent[-1][1]["assistant"] == "general-assistant" and "assistant_version" not in sent[-1][1]
