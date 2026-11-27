"""Konuşmacı doğrulama hat testleri (KV adım 4b): gerçek Pipecat hattı `VADProcessor` (Pipecat'in `VADAnalyzer` uzantı
noktasında genliğe bakan sahte çözümleyici) → (kapı) → `HisarSTT` (sahte istemci, `transcribe` sayılır) → `user_agg`
(tur olayları). Davranış ölçülür: tur olayı, kesme karesi, yazıya dökme sayısı, STT'ye inen bayt, gözlemciler."""
import asyncio
import threading

import httpx
import numpy as np
from pipecat.audio.vad.vad_analyzer import VADAnalyzer, VADParams
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    EndFrame,
    InputAudioRawFrame,
    InterruptionFrame,
)
from pipecat.observers.speaking_observer import SpeakingObserver, SpeechEventKind
from pipecat.observers.user_bot_latency_observer import MeasuredFrom
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair, LLMUserAggregatorParams
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.tests.utils import QueuedFrameProcessor
from pipecat.turns.user_start import VADUserTurnStartStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.workers.runner import WorkerRunner

from agent.clients import HisarClient
from agent.services import CallStats, HisarSTT
from agent.session import observers
from agent.speaker import SpeakerGate, SpeakerParams
from agent.speaker_model import GateObserver, SpeakerStats

RATE = 16_000
USER, OTHER = 10_000, 20_000                 # genlik = konuşmacı kimliği (VAD sesi duysun diye yüksek)
PARAMS = SpeakerParams(threshold=0.5, enroll_ms=400, window_ms=300, min_ms=200, reject_streak=0)


class LoudVAD(VADAnalyzer):
    """Genlik varsa konuşma (Pipecat'in VAD uzantı noktası); ses düzeyi eşiği kapalı."""

    def __init__(self):
        super().__init__(sample_rate=RATE, params=VADParams(stop_secs=0.3, min_volume=0.0))

    def num_frames_required(self) -> int:
        return 320

    def voice_confidence(self, buffer: bytes) -> float:
        return 1.0 if np.abs(np.frombuffer(buffer, dtype=np.int16)).max(initial=0) > 0 else 0.0


class Embedder:
    dim = 8

    def __init__(self):
        self.fail, self.delay = False, None

    def embed(self, samples, rate):
        if self.delay is not None:
            self.delay.wait(5)
        if self.fail:
            raise RuntimeError("onnx")
        values = np.abs(np.round(samples * 32768)).astype(int)
        values = values[values > 0]
        who = int(np.bincount(values // 5000).argmax()) if values.size else 0
        v = [0.0] * self.dim
        v[min(who, self.dim - 1)] = 1.0
        return v


class Line:
    """Hattı kurar ve koşar; `transcribe` çağrıları, tur olayları, aşağı / yukarı kareler toplanır."""

    def __init__(self, gate: bool, embedder: Embedder | None = None, observer=None):
        self.transcribed: list[bytes] = []
        self.turns = 0

        def handler(request: httpx.Request) -> httpx.Response:
            self.transcribed.append(request.content)
            return httpx.Response(200, json={"text": "evet"})
        client = HisarClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "http://voice",
                             "http://agent", "sk")
        self.stt = HisarSTT(client, CallStats())
        self.stats = SpeakerStats()
        self.gate = SpeakerGate(embedder or Embedder(), PARAMS, self.stats, asyncio.Semaphore(2)) if gate else None
        start = [VADUserTurnStartStrategy(enable_interruptions=True)]
        self.user_agg, _ = LLMContextAggregatorPair(LLMContext(), user_params=LLMUserAggregatorParams(
            user_turn_strategies=UserTurnStrategies(start=start)))

        @self.user_agg.event_handler("on_user_turn_started")
        async def _turn(_agg, _strategy):
            self.turns += 1
        self.observer = observer
        self.down, self.up = asyncio.Queue(), asyncio.Queue()

    async def run(self, script) -> None:
        source = QueuedFrameProcessor(queue=self.up, queue_direction=FrameDirection.UPSTREAM, ignore_start=True)
        sink = QueuedFrameProcessor(queue=self.down, queue_direction=FrameDirection.DOWNSTREAM, ignore_start=True)
        stt_in = Tap()
        parts = [source, VADProcessor(vad_analyzer=LoudVAD()), *([self.gate] if self.gate else []), stt_in,
                 self.stt, self.user_agg, sink]
        self.stt_in = stt_in
        watch = []
        if self.observer is not None:
            watch = [GateObserver(self.observer, self.gate) if self.gate else self.observer]
        worker = PipelineWorker(Pipeline(parts), cancel_on_idle_timeout=False, observers=watch)
        started = asyncio.Event()

        @worker.event_handler("on_pipeline_started")
        async def _started(_w, _f):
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
                    await asyncio.sleep(0.001)           # VAD çözümleyicisi kare başına koşar
            await asyncio.sleep(0.1)
            await worker.queue_frame(EndFrame())

        runner = WorkerRunner(handle_sigint=False)
        await runner.add_workers(worker)
        await asyncio.gather(runner.run(), push())

    def frames(self, queue) -> list:
        out = []
        while not queue.empty():
            out.append(queue.get_nowait())
        return out


class Tap(FrameProcessor):
    """STT'ye inen kareleri (ses ve denetim) sırasıyla kaydeder."""

    def __init__(self):
        super().__init__()
        self.seen: list = []

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if direction is FrameDirection.DOWNSTREAM:
            self.seen.append(frame)
        await self.push_frame(frame, direction)


def audio(who: int, n: int) -> list[InputAudioRawFrame]:
    return [InputAudioRawFrame(audio=np.full(320, who, dtype=np.int16).tobytes(), sample_rate=RATE, num_channels=1)
            for _ in range(n)]


def speech(who: int, frames: int) -> list:
    """Konuşma ve ardından VAD'ın bitişe karar verdiği kadar sessizlik (stop_secs 0,3 sn = 15 kare + pay)."""
    return [*audio(who, frames), *audio(0, 20), 0.05]


ENROLL = [*audio(0, 5), *speech(USER, 30), *audio(0, 5), 0.05]       # kayıt: 600 ms kullanıcı
# Üretimdeki gibi 20 ms'de bir sessiz kare: karar bir sonraki sistem karesinde uygulanır
TAIL = [x for f in audio(0, 25) for x in (f, 0.02)]


def kinds(frames) -> list[str]:
    return [type(f).__name__ for f in frames if not isinstance(f, InputAudioRawFrame)]


async def test_without_gate_vad_reaches_stt_and_turns_like_before():
    """Test 1: kapı yokken VAD başlangıcında tur olayı, bot konuşurken kesme, bitişte bir kez yazıya dökme."""
    line = Line(gate=False)
    await line.run([(FrameDirection.UPSTREAM, BotStartedSpeakingFrame()), 0.02, *audio(0, 5), *speech(USER, 30)])
    assert line.turns == 1 and len(line.transcribed) == 1
    assert any(isinstance(f, InterruptionFrame) for f in line.frames(line.up) + line.frames(line.down))


async def test_accepted_segment_transcribed_once_in_order():
    """Test 5: kabulde bir kez yazıya dökme; STT'ye inen ses girişle bayt bayt aynı; denetim kareleri sırada."""
    line = Line(gate=True)
    script = [*ENROLL, *speech(USER, 30)]
    await line.run(script)
    assert line.stats.accepted == 1 and len(line.transcribed) == 2       # kayıt parçası + kabul edilen
    sent = b"".join(f.audio for f in script if isinstance(f, InputAudioRawFrame))
    got = b"".join(f.audio for f in line.stt_in.seen if isinstance(f, InputAudioRawFrame))
    assert got == sent
    k = kinds(line.stt_in.seen)
    vad = [x for x in k if x.startswith("VADUser")]
    assert vad == ["VADUserStartedSpeakingFrame", "VADUserStoppedSpeakingFrame"] * 2
    # "durdu" karesinden sonra gelen sessizlik onun ardından iner (kare sırası)
    seen = line.stt_in.seen
    stop = max(i for i, f in enumerate(seen) if type(f).__name__ == "VADUserStoppedSpeakingFrame")
    starts = [i for i, f in enumerate(seen) if type(f).__name__ == "VADUserStartedSpeakingFrame"]
    loud_after = [f for f in seen[stop:] if isinstance(f, InputAudioRawFrame) and f.audio[:2] != b"\x00\x00"]
    assert starts[-1] < stop and not loud_after


async def test_rejected_segment_is_not_transcribed_and_opens_no_turn():
    """Test 6: retle yazıya dökme yok, tur olayı yok, kesme yok."""
    line = Line(gate=True)
    await line.run([*ENROLL, (FrameDirection.UPSTREAM, BotStartedSpeakingFrame()), 0.02, *speech(OTHER, 30)])
    assert line.stats.rejected == 1 and len(line.transcribed) == 1       # yalnızca kayıt parçası
    assert line.turns == 1                                                 # kayıt parçasının turu
    # Kesme karesi yalnızca kayıt parçasının turundan (tur başına bir); reddedilen parça kesme üretmez
    assert sum(isinstance(f, InterruptionFrame) for f in line.frames(line.down)) == 1


async def test_compute_error_releases_held_and_transcribes():
    """Test 10: hesap hatasında kapı pasif, tutulanlar iletilir, yazıya dökülür."""
    emb = Embedder()
    line = Line(gate=True, embedder=emb)
    await line.run([*ENROLL, lambda: setattr(emb, "fail", True), *speech(USER, 30)])
    assert line.stats.failed == 1 and len(line.transcribed) == 2 and line.turns == 2


async def test_pending_decision_and_next_segment_both_decided():
    """Test 15: karar beklenirken ikinci parça başlar; ikisi de kendi kararını alır, kare kaybolmaz."""
    release = threading.Event()
    emb = Embedder()
    line = Line(gate=True, embedder=emb)
    await line.run([*ENROLL, lambda: setattr(emb, "delay", release), *speech(OTHER, 30), *speech(USER, 30),
                    release.set, *TAIL])
    assert (line.stats.rejected, line.stats.accepted) == (1, 1)
    assert len(line.transcribed) == 2                                     # kayıt + kullanıcının ikinci parçası
    loud = [f.audio[:2] for f in line.stt_in.seen if isinstance(f, InputAudioRawFrame)]
    assert loud.count(np.int16(USER).tobytes()) == 30 + 30                 # kayıt + kabul edilen parça, eksiksiz
    release2 = threading.Event()
    emb2 = Embedder()
    line2 = Line(gate=True, embedder=emb2)
    await line2.run([*ENROLL, lambda: setattr(emb2, "delay", release2), *speech(USER, 30), *speech(USER, 30),
                     release2.set, *TAIL])
    assert line2.stats.accepted == 2 and len(line2.transcribed) == 3


async def test_observers_see_gate_output_only():
    """Test 16: kapı açıkken reddedilen arka plan parçası konuşma süresine girmez; kabul edilen girer."""
    events = []
    speaking = SpeakingObserver()

    @speaking.event_handler("on_speech_event")
    async def _ev(_o, event):
        if event.kind == SpeechEventKind.USER_SPEECH_STOPPED:
            events.append(event)
    line = Line(gate=True, observer=speaking)
    await line.run([*ENROLL, *speech(OTHER, 30), *speech(USER, 30)])
    assert line.stats.rejected == 1 and line.stats.accepted == 1
    assert len(events) == 2                                               # kayıt + kabul; reddedilen yok


async def test_latency_is_measured_from_the_users_stop_not_the_rejected_segment():
    """Test 16 (gecikme): reddedilen arka plan parçası UserBotLatencyObserver'ı sıfırlamaz; gecikme kullanıcının
    bitişinden ölçülür (aradaki 0,6 sn bekleme ölçüme girer)."""
    measured, breakdowns = [], []
    stats = CallStats()
    latency, _ = observers(stats)                                 # Test 8 (GA): kaydın beklemesi gerçek gözlemciden

    @latency.event_handler("on_latency_measured")
    async def _m(_o, seconds):
        measured.append(seconds)

    @latency.event_handler("on_latency_breakdown")
    async def _b(_o, breakdown):
        breakdowns.append(breakdown)
    line = Line(gate=True, observer=latency)
    await line.run([*ENROLL, *speech(USER, 30), 0.6, *speech(OTHER, 30), BotStartedSpeakingFrame(), *TAIL])
    assert line.stats.rejected == 1 and line.stats.accepted == 1
    assert measured and measured[-1] > 0.8                    # reddedilen parçanın bitişinden ölçülseydi ≈ 0,3 sn
    last = breakdowns[-1]
    assert last.measured_from == MeasuredFrom.USER_SILENCE and abs(last.total_secs - measured[-1]) < 0.01
    await asyncio.sleep(0.01)
    assert len(stats.latency) == 1 and abs(stats.latency[0] - measured[-1] * 1000) < 10
    assert abs(sum(stats.summary()["latency_parts"].values()) - stats.latency[0]) <= len(stats.parts)

