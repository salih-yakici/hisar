"""Konuşmacı doğrulama kapısı (KV, ADR-089 ek 6): sahte `Embedder` (ses örneğinin genliğine gömülü "konuşmacı"
kimliğinden belirli iz), gerçek sherpa-onnx `SpeakerEmbeddingManager` (kosinüs), gerçek Pipecat hattı."""
import asyncio
import json
import threading
from pathlib import Path

import numpy as np
import pytest
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    EndFrame,
    InputAudioRawFrame,
    InterruptionFrame,
    TextFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.frame_processor import FrameDirection
from pipecat.tests.utils import QueuedFrameProcessor
from pipecat.workers.runner import WorkerRunner

from agent import speaker_model
from agent.services import CallStats
from agent.session import finish_call, parse_ticket
from agent.speaker import SpeakerGate, SpeakerParams
from agent.speaker_model import SpeakerStats, load_speaker_model

RATE = 16_000
USER, OTHER = 1000, 3000                    # genlik = konuşmacı kimliği
PARAMS = SpeakerParams(threshold=0.5, enroll_ms=400, window_ms=300, min_ms=200, reject_streak=2)
UP = "up"


class FakeEmbedder:
    """Örneklerin baskın genliği → tek sıcak iz (aynı kişi 1, farklı kişi 0 benzerlik)."""
    dim = 8

    def __init__(self, delay: threading.Event | None = None, fail: bool = False):
        self.calls, self.delay, self.fail = 0, delay, fail

    def embed(self, samples, sample_rate):
        self.calls += 1
        if self.delay is not None:
            self.delay.wait(5)                        # iş parçacığında: olay kurulana kadar (en çok 5 sn)
        if self.fail:
            raise RuntimeError("onnx")
        values = np.abs(np.round(samples * 32768)).astype(int)
        values = values[values > 0]
        who = int(np.bincount(values // 1000).argmax()) if values.size else 0
        v = [0.0] * self.dim
        v[min(who, self.dim - 1)] = 1.0
        return v


def audio(who: int, n: int = 1) -> list[InputAudioRawFrame]:
    return [InputAudioRawFrame(audio=np.full(320, who, dtype=np.int16).tobytes(), sample_rate=RATE, num_channels=1)
            for _ in range(n)]                       # 20 ms


def segment(who: int, frames: int) -> list:
    """Konuşma başı (VAD kararından önce STT'ye geçen 10 kare), başlangıç, parça, bitiş."""
    return [*audio(who, 10), VADUserStartedSpeakingFrame(start_secs=0.2), *audio(who, frames),
            VADUserStoppedSpeakingFrame()]


def gate(embedder=None, params=PARAMS) -> tuple[SpeakerGate, SpeakerStats]:
    stats = SpeakerStats()
    return SpeakerGate(embedder or FakeEmbedder(), params, stats, asyncio.Semaphore(2)), stats


async def drive(processor, script, end: bool = True) -> list:
    """Kareleri sırayla verir (`UP` ile işaretli olan yukarı); sayı bekleme (sn), çağrılabilir o anda koşar; aşağı
    inen kareleri döner."""
    down, up = asyncio.Queue(), asyncio.Queue()
    source = QueuedFrameProcessor(queue=up, queue_direction=FrameDirection.UPSTREAM, ignore_start=True)
    sink = QueuedFrameProcessor(queue=down, queue_direction=FrameDirection.DOWNSTREAM, ignore_start=True)
    worker = PipelineWorker(Pipeline([source, processor, sink]), cancel_on_idle_timeout=False)
    started = asyncio.Event()

    @worker.event_handler("on_pipeline_started")
    async def _started(_worker, _frame):
        started.set()

    async def push():
        await asyncio.wait_for(started.wait(), 2)
        for item in script:
            if isinstance(item, (int, float)):
                await asyncio.sleep(item)
            elif callable(item):
                item()
            elif isinstance(item, tuple):
                await worker.queue_frame(item[1], FrameDirection.UPSTREAM)
            else:
                await worker.queue_frame(item, FrameDirection.DOWNSTREAM)
        if end:
            await worker.queue_frame(EndFrame())

    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)
    await asyncio.gather(runner.run(), push())
    out = []
    while not down.empty():
        out.append(await down.get())
    return [f for f in out if not isinstance(f, EndFrame)]


ENROLL = [*segment(USER, 20), 0.05, *audio(0, 2)]            # 400 ms kullanıcı → kayıt dolar


def kinds(frames) -> list[str]:
    return [type(f).__name__ for f in frames if not isinstance(f, InputAudioRawFrame)]


def voiced(frames, who) -> int:
    return sum(1 for f in frames if isinstance(f, InputAudioRawFrame) and f.audio[:2] == np.int16(who).tobytes())


async def test_enrollment_passes_everything_then_activates():
    g, stats = gate()
    out = await drive(g, ENROLL)
    assert kinds(out) == ["VADUserStartedSpeakingFrame", "VADUserStoppedSpeakingFrame"]
    assert voiced(out, USER) == 30 and stats.enrolled == 1 and g._state.value == "active"


async def test_segment_started_while_bot_speaks_is_not_enrolled():
    g, stats = gate()
    await drive(g, [(UP, BotStartedSpeakingFrame()), 0.02, *segment(USER, 20), 0.05,
                    (UP, BotStoppedSpeakingFrame()), *audio(0, 2)])
    assert stats.enrolled == 0 and g._state.value == "enroll"


async def test_dissimilar_segment_restarts_enrollment():
    g, stats = gate(params=SpeakerParams(0.5, enroll_ms=600, window_ms=300, min_ms=200, reject_streak=2))
    await drive(g, [*segment(USER, 20), 0.05, *segment(OTHER, 20), 0.05, *audio(0, 2)])
    assert (stats.enroll_restarts, stats.enrolled) == (1, 0)


async def test_accepted_segment_reaches_stt_in_order_once_and_interruptions_do_not_wait():
    g, stats = gate()
    sent = [*ENROLL]
    later = segment(USER, 25)
    out = await drive(g, [*sent, *later[:12], 0.02, InterruptionFrame(), 0.02, *later[12:], 0.05, *audio(0, 2)])
    sent_audio = b"".join(f.audio for f in [*sent, *later, *audio(0, 2)] if isinstance(f, InputAudioRawFrame))
    got_audio = b"".join(f.audio for f in out if isinstance(f, InputAudioRawFrame))
    assert got_audio == sent_audio                               # bayt bayt aynı, konuşma başı tekrar etmez
    k = kinds(out)
    assert k.count("VADUserStartedSpeakingFrame") == 2 and k.count("VADUserStoppedSpeakingFrame") == 2
    assert stats.accepted == 1 and stats.rejected == 0
    # Kesme karesi tutulan parçanın iletilmesini beklemez: ikinci başlangıçtan önce aşağı iner
    assert k.index("InterruptionFrame") < len(k) - 1 - k[::-1].index("VADUserStartedSpeakingFrame")


async def test_rejected_segment_never_reaches_stt():
    g, stats = gate()
    out = await drive(g, [*ENROLL, *segment(OTHER, 25), 0.05, *audio(0, 2)])
    assert kinds(out).count("VADUserStartedSpeakingFrame") == 1          # yalnızca kayıttaki parça
    assert voiced(out, OTHER) == 10                                       # yalnızca VAD öncesi konuşma başı
    assert (stats.rejected, stats.accepted) == (1, 0) and sum(stats.scores) >= 1 and stats.scores[0] >= 1


async def test_reject_then_accept_in_same_segment_opens_from_accepted_window():
    g, stats = gate()
    seg = [*audio(OTHER, 10), VADUserStartedSpeakingFrame(start_secs=0.2), *audio(OTHER, 16), 0.05,
           *audio(USER, 16), 0.05, *audio(USER, 4), VADUserStoppedSpeakingFrame(), 0.05, *audio(0, 2)]
    out = await drive(g, [*ENROLL, *seg])
    assert kinds(out).count("VADUserStartedSpeakingFrame") == 2 and stats.accepted == 1
    assert voiced(out, OTHER) <= 12                       # reddedilen pencere iletilmez (konuşma başı + sınır)


async def test_short_segments_follow_min_ms_rule():
    g, stats = gate()
    out = await drive(g, [*ENROLL, *segment(OTHER, 5), 0.05, *audio(0, 2),          # 100 ms < min: geçer (K4)
                          *segment(OTHER, 12), 0.05, *audio(0, 2)])                  # 240 ms ≥ min: puanlanır
    assert stats.short_passed == 1 and stats.rejected == 1
    assert kinds(out).count("VADUserStartedSpeakingFrame") == 2


async def test_reject_streak_turns_gate_passive_and_zero_never_does():
    g, stats = gate()
    script = [*ENROLL] + [x for _ in range(3) for x in (*segment(OTHER, 20), 0.05, *audio(0, 2))]
    out = await drive(g, script)
    assert (stats.rejected, stats.fallback, g._state.value) == (2, 1, "passive")
    assert kinds(out).count("VADUserStartedSpeakingFrame") == 2                # üçüncü parça geçer
    g0, stats0 = gate(params=SpeakerParams(0.5, 400, 300, 200, reject_streak=0))
    await drive(g0, script)
    assert (stats0.rejected, stats0.fallback, g0._state.value) == (3, 0, "active")


@pytest.fixture
def fresh_model(monkeypatch):
    monkeypatch.setattr(speaker_model, "_loaded", False)
    monkeypatch.setattr(speaker_model, "_model", None)
    monkeypatch.setattr(speaker_model, "_model_lock", asyncio.Lock())


async def test_model_load_failure_is_kept_and_warned_once(fresh_model):
    from loguru import logger
    calls, seen = [], []

    def broken(path):
        calls.append(path)
        raise FileNotFoundError(path)
    sink = logger.add(lambda m: seen.append(m.record["message"]), level="WARNING")
    try:
        first, second = await asyncio.gather(load_speaker_model("/yok.onnx", broken),
                                             load_speaker_model("/yok.onnx", broken))
        third = await load_speaker_model("/yok.onnx", broken)
    finally:
        logger.remove(sink)
    assert (first, second, third, len(calls)) == (None, None, None, 1)
    assert seen.count("voice.speaker_unavailable") == 1


async def test_concurrent_first_calls_load_once(fresh_model):
    calls = []

    def loader(path):
        calls.append(path)
        return FakeEmbedder()
    a, b = await asyncio.gather(load_speaker_model("/m.onnx", loader), load_speaker_model("/m.onnx", loader))
    assert a is b and len(calls) == 1


async def test_compute_error_turns_gate_passive_and_releases_held_frames():
    from loguru import logger
    emb = FakeEmbedder()
    g, stats = gate(emb)
    seen = []
    sink = logger.add(lambda m: seen.append(m.record["message"]), level="WARNING")
    try:
        out = await drive(g, [*ENROLL, lambda: setattr(emb, "fail", True), *segment(USER, 25), 0.05, *audio(0, 2)])
    finally:
        logger.remove(sink)
    assert stats.failed == 1 and g._state.value == "passive"
    assert kinds(out).count("VADUserStartedSpeakingFrame") == 2 and voiced(out, USER) == 65   # tutulan kaybolmaz
    assert seen.count("voice.speaker_failed") == 1


class RecordingManager:
    """Gerçek sherpa-onnx yöneticisi; `remove` çağrıları kaydedilir."""

    def __init__(self):
        self.inner, self.removed = speaker_model.new_manager(FakeEmbedder.dim), []

    def add(self, name, embedding):
        return self.inner.add(name, embedding)

    def score(self, name, embedding):
        return self.inner.score(name, embedding)

    def remove(self, name):
        self.removed.append(name)
        return self.inner.remove(name)


async def test_end_during_compute_then_audio_and_cleanup_without_end():
    release = threading.Event()
    emb, manager, seen = FakeEmbedder(), RecordingManager(), {}
    stats = SpeakerStats()
    g = SpeakerGate(emb, PARAMS, stats, asyncio.Semaphore(2), manager=manager)
    try:
        out = await drive(g, [*ENROLL, lambda: setattr(emb, "delay", release), *audio(USER, 10),
                              VADUserStartedSpeakingFrame(start_secs=0.2), *audio(USER, 16), 0.02,
                              lambda: seen.setdefault("task", g._job.task if g._job else None), EndFrame(),
                              *audio(USER, 3), VADUserStoppedSpeakingFrame()], end=False)
    finally:
        release.set()
    assert seen["task"] is not None and seen["task"].cancelled()          # süren hesap iptal edildi
    assert "user" in manager.removed and g._manager is None and g._held == []
    assert stats.accepted == 0                                             # geciken sonuç uygulanmadı
    assert kinds(out) == ["VADUserStartedSpeakingFrame", "VADUserStoppedSpeakingFrame"]   # yalnızca kayıt parçası
    g2, _ = gate()
    await g2.cleanup()                                         # EndFrame / CancelFrame gelmeden: hata yok
    assert g2.closed


async def test_single_compute_task_and_non_system_frame_does_not_apply_result():
    release = threading.Event()
    emb = FakeEmbedder()
    g, stats = gate(emb)
    seen = {}

    def snapshot():
        seen["calls"], seen["skipped"] = emb.calls, stats.windows_skipped

    def after_text():
        seen["pending"] = g._job is not None and g._job.done

    try:
        await drive(g, [*ENROLL, lambda: setattr(emb, "delay", release), *audio(USER, 10),
                        VADUserStartedSpeakingFrame(start_secs=0.2), *audio(USER, 40), 0.05, snapshot,
                        release.set, 0.05, TextFrame("x"), 0.05, after_text, *audio(USER, 1), 0.02])
    finally:
        release.set()
    assert seen["calls"] == 2 and seen["skipped"] >= 1           # kayıt + ilk pencere; ikinci pencere görev açmadı
    assert seen["pending"] is True                               # sistem dışı kare kararı uygulamadı
    assert stats.accepted == 1                                    # sonraki ses karesinde uygulandı


def test_stats_line_has_counts_and_ten_bins_only():
    s = SpeakerStats(accepted=3, rejected=1, compute_ms=[8.0, 12.0])
    for v in (0.95, 0.31, 0.34, -0.2, 1.0):
        s.score(v)
    line = s.line()
    assert s.scores == [1, 0, 0, 2, 0, 0, 0, 0, 0, 2] and sum(s.scores) == 5
    assert line.startswith("voice.speaker ") and "scores=[1, 0, 0, 2, 0, 0, 0, 0, 0, 2]" in line
    assert "compute_ms_avg=10 compute_ms_max=12" in line


async def test_finish_call_keeps_speaker_counts_out_of_the_call_record():
    """Test 12: görüşme kaydı gövdesinde konuşmacı alanı yok; ayrı `voice.speaker` satırı JSON ve yalnızca sayaçlar."""
    import io
    import time

    import httpx
    from loguru import logger

    import agent
    from agent.clients import HisarClient
    bodies = []

    def handler(request):
        bodies.append(request.content)
        return httpx.Response(204)
    client = HisarClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "http://voice", "http://agent",
                         "sk")
    ticket = parse_ticket(json.dumps({"tenant_id": "t", "assistant": "a", "key": "k", "voice": {"voice": "ebru"}}))
    stats = SpeakerStats(enrolled=1, accepted=2, rejected=1)
    stats.score(0.72)
    out = io.StringIO()
    sink = logger.add(out, **agent.SINK_OPTIONS)
    try:
        await finish_call(client, ticket, CallStats(), stats, time.time(), "client_left")
    finally:
        logger.remove(sink)
    body = json.loads(bodies[0])
    assert not any(k == "speaker" or k.startswith("speaker_") or k == "scores" for k in body)
    lines = [json.loads(x)["record"]["message"] for x in out.getvalue().splitlines()]
    assert lines == [stats.line()] and "scores=[0, 0, 0, 0, 0, 0, 0, 1, 0, 0]" in lines[0]
    # main.py'nin voice.call_ended satırı finish_call dönüşünden değişmeden kurulur (yalnızca neden ve tur sayısı)
    summary = await finish_call(client, ticket, CallStats(), stats, time.time(), "client_left")
    assert (summary["end_reason"], summary["turns"]) == ("client_left", 0)
    main_src = (Path(agent.__file__).parent / "main.py").read_text()
    assert 'logger.info(f"voice.call_ended reason={summary[\'end_reason\']} turns={summary[\'turns\']}")' in main_src


def test_ticket_speaker_is_optional_and_clamped():
    base = {"tenant_id": "t", "assistant": "a", "key": "k", "voice": {"voice": "ebru"}}
    assert parse_ticket(json.dumps(base)).speaker is None
    assert parse_ticket(json.dumps({**base, "speaker": "bozuk"})).speaker is None
    assert parse_ticket(json.dumps({**base, "speaker": {"threshold": 0.3}})).speaker is None
    p = parse_ticket(json.dumps({**base, "speaker": {"threshold": 0.99, "enroll_ms": 10, "window_ms": 500,
                                                     "min_ms": 1500, "reject_streak": 99}})).speaker
    assert p == SpeakerParams(threshold=0.90, enroll_ms=1000, window_ms=500, min_ms=500, reject_streak=20)
