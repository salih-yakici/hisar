"""Konuşmacı doğrulama (KV, ADR-089 ek 6): kullanıcının yanındaki başka insan seslerini ayıklayan kapı.

Hatta `VADProcessor`'dan sonra, STT'den önce bir Pipecat `FrameProcessor`. Görüşmenin ilk kullanıcı konuşmasından
(bot susarken) oturum içi ses izi çıkarılır (kayıt); sonra her konuşma parçasının ilk penceresi bu izle karşılaştırılır.
Reddedilen parça STT'ye ve tur denetleyicisine ulaşmaz: yazıya dökülmez, botu kesmez. İz çıkarma 3D-Speaker CAM++
(sherpa-onnx `SpeakerEmbeddingExtractor`), karşılaştırma sherpa-onnx `SpeakerEmbeddingManager` (kosinüs); kendi
benzerlik kodumuz yok.

Kurallar (plan KV sürüm 5 › Tasarım › `SpeakerGate`):
- Durum yalnızca `SystemFrame` işlenirken (Pipecat'in giriş görevi) okunur ve yazılır; sistem dışı kareler olduğu gibi
  geçer. Tek ayrık durum `EndFrame` / `cleanup()`'ın beklemesiz `closed` ataması.
- Kapı başına en çok bir hesap görevi; görev yalnızca iz çıkarır (`to_thread`), sonucu durum alanına yazar. Karar,
  sonuç hazır olduktan sonraki ilk sistem karesinde uygulanır; yönetici çağrıları orada, olay döngüsünde.
- Konuşma başı (`start_secs`) yalnızca iz hesabına girer; aşağı yeniden iletilmez (STT'ye zaten geçmiştir).
- Ses izi yalnızca oturum belleğinde; diske, loga, kayda yazılmaz. Logda içeriksiz sayaçlar ve 10 dilimlik puan sayımı.
"""
from __future__ import annotations

import asyncio
import time
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol

import numpy as np
from loguru import logger
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    CancelFrame,
    EndFrame,
    Frame,
    InputAudioRawFrame,
    SystemFrame,
    UserSpeakingFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

PRE_ROLL_MAX_S = 1.0          # konuşma başı halka tamponu (Silero start_secs bundan kısa)


@dataclass(frozen=True)
class SpeakerParams:
    """Kurumun kısıtları (biletle; portal-api `voice_speaker_*`, sınırlanmış)."""
    threshold: float          # kosinüs benzerliği, 0.10–0.90
    enroll_ms: int
    window_ms: int
    min_ms: int
    reject_streak: int        # 0 = emniyet kapalı


class Embedder(Protocol):
    def embed(self, samples: np.ndarray, sample_rate: int) -> list[float]: ...

    @property
    def dim(self) -> int: ...


class SherpaEmbedder:
    """3D-Speaker CAM++ (sherpa-onnx). Süreçte tek örnek; her hesap kendi akışıyla (`compute` const, GIL bırakır)."""

    def __init__(self, model: str) -> None:
        import sherpa_onnx
        config = sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=model, num_threads=1, debug=False, provider="cpu")
        if not config.validate():
            raise ValueError("speaker model config invalid")
        self._extractor = sherpa_onnx.SpeakerEmbeddingExtractor(config)

    @property
    def dim(self) -> int:
        return self._extractor.dim

    def embed(self, samples: np.ndarray, sample_rate: int) -> list[float]:
        stream = self._extractor.create_stream()
        stream.accept_waveform(sample_rate=sample_rate, waveform=samples)
        stream.input_finished()
        if not self._extractor.is_ready(stream):
            raise ValueError("speaker audio too short")
        return list(self._extractor.compute(stream))


def new_manager(dim: int):
    import sherpa_onnx
    return sherpa_onnx.SpeakerEmbeddingManager(dim)


_loaded = False
_model: Embedder | None = None
_model_lock = asyncio.Lock()
_workers: asyncio.Semaphore | None = None


async def load_speaker_model(path: str, loader=SherpaEmbedder) -> Embedder | None:
    """Süreçte tek yükleme (`run_call`'da `build_pipeline`'dan önce): kilit altında, `to_thread` ile; sonuç (model
    ya da kullanılamaz) süreç boyunca saklanır. Yüklenemezse tek WARNING, özellik süreç boyunca pasif."""
    global _loaded, _model
    async with _model_lock:
        if not _loaded:
            try:
                _model = await asyncio.to_thread(loader, path)
            except Exception as exc:  # noqa: BLE001 — model yoksa ses bugünkü gibi geçer (görüşme kesilmez; §4.2.6)
                logger.opt(exception=exc).warning("voice.speaker_unavailable")
                _model = None
            _loaded = True
    return _model


def workers(count: int) -> asyncio.Semaphore:
    """Süreçte eşzamanlı iz hesabı sınırı (`VOICE_AGENT_SPEAKER_WORKERS`)."""
    global _workers
    if _workers is None:
        _workers = asyncio.Semaphore(max(1, count))
    return _workers


@dataclass
class SpeakerStats:
    """Görüşme başına içeriksiz sayaçlar ve puan dağılımı (kalıcı tanı ölçüsü). `CallStats`'ın parçası değildir:
    görüşme kaydına (voice-service) gitmez, `run_call` ayrı log satırı yazar."""
    enrolled: int = 0
    enroll_restarts: int = 0
    accepted: int = 0
    rejected: int = 0
    short_passed: int = 0
    fallback: int = 0
    failed: int = 0
    windows_skipped: int = 0
    compute_ms: list[float] = field(default_factory=list)
    scores: list[int] = field(default_factory=lambda: [0] * 10)

    def score(self, value: float) -> None:
        self.scores[min(9, max(0, int(np.floor(value * 10))))] += 1

    def line(self) -> str:
        avg = round(sum(self.compute_ms) / len(self.compute_ms)) if self.compute_ms else 0
        peak = round(max(self.compute_ms)) if self.compute_ms else 0
        return (f"voice.speaker enrolled={self.enrolled} accepted={self.accepted} rejected={self.rejected} "
                f"short_passed={self.short_passed} fallback={self.fallback} failed={self.failed} "
                f"enroll_restarts={self.enroll_restarts} windows_skipped={self.windows_skipped} "
                f"compute_ms_avg={avg} compute_ms_max={peak} scores={self.scores}")


class _State(Enum):
    ENROLL = "enroll"
    ACTIVE = "active"
    PASSIVE = "passive"


@dataclass
class _Job:
    kind: str                 # "enroll" · "window"
    ms: float                 # puanlanan konuşma süresi (kayıtta toplama sayılır)
    boundary: int = 0         # iletim tamponunda bu pencerenin son karesinden sonraki konum
    done: bool = False
    embedding: list[float] | None = None
    error: bool = False
    compute_ms: float = 0.0


class SpeakerGate(FrameProcessor):
    def __init__(self, embedder: Embedder, params: SpeakerParams, stats: SpeakerStats, workers: asyncio.Semaphore,
                 manager=None, **kwargs) -> None:
        super().__init__(**kwargs)
        self._embedder, self._params, self._stats, self._sem = embedder, params, stats, workers
        self._manager = manager if manager is not None else new_manager(embedder.dim)
        self._state = _State.ENROLL
        self.closed = False
        self._bot_speaking = False
        self._pre: deque[bytes] = deque()           # konuşma başı halkası (yalnızca iz hesabına)
        self._pre_bytes = 0
        self._rate = 16_000
        # Parça durumu
        self._in_segment = False
        self._eligible = False                      # kayıtta: bot susarken başladı
        self._seg_audio = bytearray()               # iz hesabı için: konuşma başı + parça (ya da ret sonrası pencere)
        self._seg_ms = 0.0
        self._win_ms = 0.0                          # pencerenin konuşması (konuşma başı sayılmaz)
        self._holding = False                       # etkin durumda karar bekleniyor (kabulden sonra parça geçer)
        self._held_start: Frame | None = None
        self._held: list[Frame] = []                # iletim tamponu (yalnızca VAD başlangıcından sonraki kareler)
        self._held_stop: Frame | None = None
        self._ended = False                         # parça bitti, karar bekliyor
        # Hesap
        self._task: asyncio.Task | None = None
        self._job: _Job | None = None
        self._candidates: list[list[float]] = []
        self._enroll_acc = 0.0
        self._streak = 0

    # --- Pipecat ---------------------------------------------------------------------------------------------------

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        if isinstance(frame, (EndFrame, CancelFrame)):
            self.closed = True                      # ilk iş, hiçbir await'ten önce
        await super().process_frame(frame, direction)
        if not isinstance(frame, SystemFrame) or self.closed:
            if self.closed and self._held_start is not None and isinstance(frame, VADUserStoppedSpeakingFrame):
                return                              # tutulan başlangıç iletilmedi: eşsiz "durdu" karesi gitmez
            await self.push_frame(frame, direction)
            return
        for f in self._apply():                     # hazır sonuç: önce tampon sırasıyla
            await self.push_frame(f, FrameDirection.DOWNSTREAM)
        if direction is FrameDirection.UPSTREAM:
            if isinstance(frame, BotStartedSpeakingFrame):
                self._bot_speaking = True
            elif isinstance(frame, BotStoppedSpeakingFrame):
                self._bot_speaking = False
            await self.push_frame(frame, direction)
            return
        for f in self._downstream(frame):
            await self.push_frame(f, FrameDirection.DOWNSTREAM)

    async def cleanup(self) -> None:
        self.closed = True                          # ilk iş, hiçbir await'ten önce
        if self._task is not None:
            await self.cancel_task(self._task)
            self._task = None
        self._held, self._held_start, self._held_stop, self._job = [], None, None, None
        self._seg_audio, self._pre = bytearray(), deque()
        if self._manager is not None:
            self._manager.remove("user")
        self._manager, self._candidates = None, []
        await super().cleanup()

    # --- Karar (yalnızca giriş görevinde) -------------------------------------------------------------------------

    def _downstream(self, frame: Frame) -> list[Frame]:
        if isinstance(frame, InputAudioRawFrame):
            return self._audio(frame)
        if isinstance(frame, VADUserStartedSpeakingFrame):
            return self._started(frame)
        if isinstance(frame, VADUserStoppedSpeakingFrame):
            return self._stopped(frame)
        if isinstance(frame, UserSpeakingFrame) and self._holding:
            self._held.append(frame)
            return []
        return [frame]

    def _audio(self, frame: InputAudioRawFrame) -> list[Frame]:
        self._rate = frame.sample_rate
        if self._in_segment:
            self._seg_audio += frame.audio
            self._seg_ms += _ms(frame.audio, frame.sample_rate)
            self._win_ms += _ms(frame.audio, frame.sample_rate)
        else:
            self._pre.append(frame.audio)
            self._pre_bytes += len(frame.audio)
            while self._pre and self._pre_bytes - len(self._pre[0]) >= PRE_ROLL_MAX_S * frame.sample_rate * 2:
                self._pre_bytes -= len(self._pre.popleft())
        if not self._holding:
            return [frame]
        self._held.append(frame)
        if not self._ended and self._win_ms >= self._params.window_ms:
            if self._job is None:
                self._start("window", self._seg_ms)
            else:                                   # kapı başına tek hesap: bu pencere atlanır
                self._stats.windows_skipped += 1
                self._seg_audio, self._win_ms = bytearray(), 0.0
        return []

    def _started(self, frame: VADUserStartedSpeakingFrame) -> list[Frame]:
        start = bytearray()
        keep = int(frame.start_secs * self._rate) * 2
        for chunk in self._pre:
            start += chunk
        self._in_segment, self._seg_audio = True, start[-keep:] if keep else bytearray()
        self._seg_ms = self._win_ms = 0.0
        self._pre, self._pre_bytes = deque(), 0
        self._ended, self._held, self._held_stop = False, [], None
        if self._state is _State.ACTIVE:
            self._holding, self._held_start = True, frame
            return []
        self._eligible = self._state is _State.ENROLL and not self._bot_speaking
        return [frame]

    def _stopped(self, frame: VADUserStoppedSpeakingFrame) -> list[Frame]:
        self._in_segment = False
        if self._state is _State.ENROLL:
            if self._eligible and self._seg_ms >= self._params.min_ms:
                if self._job is None:
                    self._start("enroll", self._seg_ms)
                else:
                    self._stats.windows_skipped += 1
            self._eligible = False
            return [frame]
        if not self._holding:
            return [frame]
        self._ended, self._held_stop = True, frame
        if self._job is not None:
            return []                               # karar sonucu bekliyor
        if self._seg_ms < self._params.min_ms:      # K4: kısa parça denetlenmeden geçer
            self._stats.short_passed += 1
            return self._release()
        if self._win_ms < self._params.min_ms:
            self._reject_segment()                  # pencereleri reddedildi; kalan kuyruk puanlanamayacak kadar kısa
            return []
        self._start("window", self._seg_ms)
        return []

    def _start(self, kind: str, ms: float) -> None:
        samples = np.frombuffer(bytes(self._seg_audio), dtype=np.int16).astype(np.float32) / 32768.0
        job = self._job = _Job(kind, ms, boundary=len(self._held))
        self._seg_audio, self._win_ms = bytearray(), 0.0   # sonraki pencere hesap başladıktan sonraki sesten
        self._task = self.create_task(self._compute(job, samples, self._rate), name="speaker_embed")

    async def _compute(self, job: _Job, samples: np.ndarray, rate: int) -> None:
        """Yalnızca iz çıkarır ve sonucu işe yazar; karar giriş görevinde. Hata yutulmaz: iş "hata" olur."""
        started = time.perf_counter()
        try:
            async with self._sem:
                job.embedding = await asyncio.to_thread(self._embedder.embed, samples, rate)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 — Pipecat görev sarmalayıcısı yutar; kapı pasife düşsün (§4.2.6)
            logger.opt(exception=exc).warning("voice.speaker_failed")
            job.error = True
        job.compute_ms = (time.perf_counter() - started) * 1000
        job.done = True

    def _apply(self) -> list[Frame]:
        job = self._job
        if job is None or not job.done:
            return []
        self._job, self._task = None, None
        self._stats.compute_ms.append(job.compute_ms)
        if job.error or job.embedding is None:
            self._stats.failed = 1
            self._state = _State.PASSIVE
            return self._release() if self._holding else []
        if job.kind == "enroll":
            self._enroll(job.embedding, job.ms)
            return []
        assert self._manager is not None
        score = self._manager.score("user", job.embedding)
        self._stats.score(score)
        if score >= self._params.threshold:
            self._stats.accepted += 1
            self._streak = 0
            return self._release()
        if not self._ended:                         # aynı parçada sonraki pencere puanlanır; reddedilen kareler düşer
            self._held = self._held[job.boundary:]
            return []
        self._reject_segment()
        return []

    def _reject_segment(self) -> None:
        """Parça boyunca kabul gelmedi: hiçbir karesi iletilmez (STT parça görmez, tur açılmaz, bot kesilmez)."""
        self._stats.rejected += 1
        self._streak += 1
        self._held, self._held_start, self._held_stop, self._holding = [], None, None, False
        if self._params.reject_streak and self._streak >= self._params.reject_streak:
            self._stats.fallback = 1
            self._state = _State.PASSIVE
            logger.warning("voice.speaker_fallback")

    def _enroll(self, embedding: list[float], ms: float) -> None:
        assert self._manager is not None
        if self._candidates:
            self._manager.add("candidate", self._candidates)
            similar = self._manager.score("candidate", embedding) >= self._params.threshold
            self._manager.remove("candidate")
            if not similar:
                self._candidates, self._enroll_acc = [], 0.0
                self._stats.enroll_restarts += 1
        self._candidates.append(embedding)
        self._enroll_acc += ms
        if self._enroll_acc >= self._params.enroll_ms:
            self._manager.add("user", self._candidates)
            self._candidates = []
            self._state, self._stats.enrolled = _State.ACTIVE, 1

    def _release(self) -> list[Frame]:
        """Tutulanı sırasıyla bırakır (başlangıç, iletim tamponu, bitmişse "durdu"); parçanın geri kalanı geçer."""
        out = [f for f in (self._held_start, *self._held, self._held_stop) if f is not None]
        self._held, self._held_start, self._held_stop, self._holding = [], None, None, False
        return out


def _ms(audio: bytes | bytearray, rate: int) -> float:
    return len(audio) / 2 / rate * 1000
