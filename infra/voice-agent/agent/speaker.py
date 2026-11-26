"""Konuşmacı doğrulama kapısı (KV, ADR-089 ek 6): kullanıcının yanındaki başka insan seslerini ayıklar.

Hatta `VADProcessor`'dan sonra, STT'den önce bir Pipecat `FrameProcessor`. Görüşmenin ilk kullanıcı konuşmasından
(bot susarken) oturum içi ses izi çıkarılır (kayıt); sonra her konuşma parçasının ilk penceresi bu izle karşılaştırılır.
Reddedilen parça STT'ye ve tur denetleyicisine ulaşmaz: yazıya dökülmez, botu kesmez. İz ve karşılaştırma
sherpa-onnx (`agent/speaker_model.py`); kendi benzerlik kodumuz yok.

Kurallar (plan KV sürüm 6 › Tasarım › `SpeakerGate`, adım 4b):
- Durum yalnızca `SystemFrame` işlenirken (Pipecat'in giriş görevi) okunur ve yazılır; sistem dışı kareler olduğu gibi
  geçer. Tek ayrık durum `EndFrame` / `cleanup()`'ın beklemesiz `closed` ataması.
- Kapı başına en çok bir hesap görevi; görev yalnızca iz çıkarır (`to_thread`), sonucu işe yazar. Karar, sonuç hazır
  olduktan sonraki ilk sistem karesinde uygulanır; yönetici çağrıları orada, olay döngüsünde.
- Sıralı karar: iletim tamponu tek sıralı kare listesi; parçanın kareleri parça numarasıyla, iki parça arasındakiler
  numarasız. Karar yalnızca kendi parçasına uygulanır; arkadaki parça sırada kalır, kendi penceresiyle puanlanır.
- Konuşma başı (`start_secs`) yalnızca iz hesabına girer; aşağı yeniden iletilmez. İz sesi parça başına en çok bir
  pencere (kayıtta `enroll_ms`).
"""
from __future__ import annotations

import asyncio
import time
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Literal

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

from agent.speaker_model import Embedder, Manager, SpeakerStats, new_manager

PRE_ROLL_MAX_S = 1.0          # konuşma başı halkası (Silero start_secs bundan kısa)
HELD = (InputAudioRawFrame, VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame, UserSpeakingFrame)


@dataclass(frozen=True)
class SpeakerParams:
    """Kurumun kısıtları (biletle; portal-api `voice_speaker_*`, sınırlanmış)."""
    threshold: float          # kosinüs benzerliği, 0.10–0.90
    enroll_ms: int
    window_ms: int
    min_ms: int
    reject_streak: int        # 0 = emniyet kapalı


class _State(Enum):
    ENROLL = "enroll"
    ACTIVE = "active"
    PASSIVE = "passive"


@dataclass
class _Segment:
    """Karar bekleyen bir konuşma parçası (etkin durumda)."""
    id: int
    audio: bytearray          # iz hesabı için: konuşma başı + pencere (ya da ret sonrası pencere); en çok bir pencere
    ms: float = 0.0           # parçanın konuşması (konuşma başı sayılmaz)
    win_ms: float = 0.0       # geçerli pencerenin konuşması
    ended: bool = False
    rejected_window: bool = False


@dataclass
class _Job:
    kind: Literal["enroll", "window"]
    segment: int              # pencere işinde parça numarası
    ms: float                 # kayıtta toplama sayılan konuşma
    done: bool = False
    embedding: list[float] | None = None
    error: bool = False
    compute_ms: float = 0.0
    task: asyncio.Task | None = field(default=None, repr=False)


class SpeakerGate(FrameProcessor):
    def __init__(self, embedder: Embedder, params: SpeakerParams, stats: SpeakerStats, workers: asyncio.Semaphore,
                 manager: Manager | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self._embedder, self._params, self._stats, self._sem = embedder, params, stats, workers
        self._manager: Manager | None = manager if manager is not None else new_manager(embedder.dim)
        self._state = _State.ENROLL
        self.closed = False
        self._bot_speaking = False
        self._rate = 16_000
        self._pre: deque[bytes] = deque()            # konuşma başı halkası (yalnızca iz hesabına)
        self._pre_bytes = 0
        self._in_segment = False
        self._next_id = 0
        # Kayıt
        self._enroll_audio: bytearray | None = None  # kayda uygun parçanın sesi (en çok enroll_ms)
        self._enroll_ms = 0.0
        self._candidates: list[list[float]] = []
        self._enroll_acc = 0.0
        # Etkin durum: sıralı karar
        self._open: list[_Segment] = []              # karar bekleyen parçalar (eskiden yeniye)
        self._held: list[tuple[int | None, Frame]] = []
        self._job: _Job | None = None
        self._streak = 0

    # --- Pipecat ---------------------------------------------------------------------------------------------------

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        if isinstance(frame, (EndFrame, CancelFrame)):
            self.closed = True                       # ilk iş, hiçbir await'ten önce
        await super().process_frame(frame, direction)
        if not isinstance(frame, SystemFrame) or self.closed:
            if self.closed and self._open and isinstance(frame, VADUserStoppedSpeakingFrame):
                return                               # tutulan başlangıç iletilmedi: eşsiz "durdu" karesi gitmez
            await self.push_frame(frame, direction)
            return
        for f in self._apply():                      # hazır sonuç: önce tampon sırasıyla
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
        self.closed = True                           # ilk iş, hiçbir await'ten önce
        job, self._job = self._job, None
        if job is not None and job.task is not None:
            await self.cancel_task(job.task)
        self._held, self._open, self._pre, self._enroll_audio = [], [], deque(), None
        if self._manager is not None:
            self._manager.remove("user")
        self._manager, self._candidates = None, []
        await super().cleanup()

    # --- Kareler (yalnızca giriş görevinde) -----------------------------------------------------------------------

    def _downstream(self, frame: Frame) -> list[Frame]:
        if not isinstance(frame, HELD):
            return [frame]                           # kesme, başlatma vb. tutulmaz
        if isinstance(frame, InputAudioRawFrame):
            self._audio(frame)
        elif isinstance(frame, VADUserStartedSpeakingFrame):
            self._started(frame)
        elif isinstance(frame, VADUserStoppedSpeakingFrame):
            self._in_segment = False
            if self._state is _State.ENROLL:
                self._enroll_stopped()
            elif self._open and not self._open[-1].ended:
                self._open[-1].ended = True
        if not self._open:
            return [frame]
        current = self._open[-1]
        part_of = not current.ended or isinstance(frame, VADUserStoppedSpeakingFrame)
        self._held.append((current.id if part_of else None, frame))
        return self._advance()

    def _audio(self, frame: InputAudioRawFrame) -> None:
        self._rate = frame.sample_rate
        ms = _ms(frame.audio, frame.sample_rate)
        if not self._in_segment:
            self._pre.append(frame.audio)
            self._pre_bytes += len(frame.audio)
            while self._pre and self._pre_bytes - len(self._pre[0]) >= PRE_ROLL_MAX_S * frame.sample_rate * 2:
                self._pre_bytes -= len(self._pre.popleft())
            return
        if self._enroll_audio is not None and self._enroll_ms < self._params.enroll_ms:
            self._enroll_audio += frame.audio
            self._enroll_ms += ms
        if self._open and not self._open[-1].ended:
            seg = self._open[-1]
            seg.ms += ms
            if seg.win_ms < self._params.window_ms:   # iz sesi en çok bir pencere
                seg.audio += frame.audio
                seg.win_ms += ms
            elif self._job is not None and self._job.segment == seg.id:
                self._stats.windows_skipped += 1      # kapı başına tek hesap: bu pencere atlanır
                seg.audio, seg.win_ms = bytearray(), 0.0

    def _started(self, frame: VADUserStartedSpeakingFrame) -> None:
        keep = int(frame.start_secs * self._rate) * 2
        start = bytearray(b"".join(self._pre))[-keep:] if keep else bytearray()
        self._pre, self._pre_bytes, self._in_segment = deque(), 0, True
        if self._state is _State.ACTIVE:
            self._enroll_audio = None                # kayıt parça ortasında bittiyse kalan ses tutulmaz
            self._next_id += 1
            self._open.append(_Segment(self._next_id, start))
        elif self._state is _State.ENROLL and not self._bot_speaking:
            self._enroll_audio, self._enroll_ms = start, 0.0
        else:
            self._enroll_audio = None

    # --- Karar ----------------------------------------------------------------------------------------------------

    def _advance(self) -> list[Frame]:
        """En eski açık parça için: kısa parça geçer, pencere doluysa (ya da bittiyse) hesap başlar."""
        out: list[Frame] = []
        while self._open and self._job is None:
            seg = self._open[0]
            if seg.ended and seg.ms < self._params.min_ms and not seg.rejected_window:
                self._stats.short_passed += 1        # K4: kısa parça denetlenmeden geçer
                out += self._settle(seg, accept=True)
                continue
            if seg.ended and seg.rejected_window and seg.win_ms < self._params.min_ms:
                out += self._reject(seg)             # pencereleri reddedildi, kuyruk puanlanamayacak kadar kısa
                continue
            if seg.win_ms >= self._params.window_ms or seg.ended:
                self._start("window", seg.id, seg.ms, seg.audio)
                seg.audio, seg.win_ms = bytearray(), 0.0
            break
        return out

    def _enroll_stopped(self) -> None:
        audio, ms, self._enroll_audio = self._enroll_audio, self._enroll_ms, None
        if audio is None or ms < self._params.min_ms:
            return
        if self._job is not None:
            self._stats.windows_skipped += 1
            return
        self._start("enroll", 0, ms, audio)

    def _start(self, kind: Literal["enroll", "window"], segment: int, ms: float, audio: bytearray) -> None:
        samples = np.frombuffer(bytes(audio), dtype=np.int16).astype(np.float32) / 32768.0
        job = self._job = _Job(kind, segment, ms)
        job.task = self.create_task(self._compute(job, samples, self._rate), name="speaker_embed")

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
        self._job = None
        self._stats.compute_ms.append(job.compute_ms)
        if job.error or job.embedding is None or self._manager is None:
            self._stats.failed = 1
            return self._passive()
        if job.kind == "enroll":
            self._enroll(self._manager, job.embedding, job.ms)
            return []
        seg = next((s for s in self._open if s.id == job.segment), None)
        if seg is None:
            return self._advance()
        score = self._manager.score("user", job.embedding)
        self._stats.score(score)
        if score >= self._params.threshold:
            self._stats.accepted += 1
            self._streak = 0
            return self._settle(seg, accept=True) + self._advance()
        if not seg.ended:                            # aynı parçada sonraki pencere ret anından sonraki sesten
            seg.rejected_window = True
            seg.audio, seg.win_ms = bytearray(), 0.0
            self._held = [(t, f) for t, f in self._held
                          if t != seg.id or isinstance(f, VADUserStartedSpeakingFrame)]
            return self._advance()
        return self._reject(seg) + self._advance()

    def _enroll(self, manager: Manager, embedding: list[float], ms: float) -> None:
        if self._candidates:
            manager.add("candidate", self._candidates)
            similar = manager.score("candidate", embedding) >= self._params.threshold
            manager.remove("candidate")
            if not similar:
                self._candidates, self._enroll_acc = [], 0.0
                self._stats.enroll_restarts += 1
        self._candidates.append(embedding)
        self._enroll_acc += ms
        if self._enroll_acc >= self._params.enroll_ms:
            manager.add("user", self._candidates)
            self._candidates = []
            self._state, self._stats.enrolled = _State.ACTIVE, 1

    def _reject(self, seg: _Segment) -> list[Frame]:
        """Parça boyunca kabul gelmedi: hiçbir karesi iletilmez (STT parça görmez, tur açılmaz, bot kesilmez)."""
        self._stats.rejected += 1
        self._streak += 1
        out = self._settle(seg, accept=False)
        if self._params.reject_streak and self._streak >= self._params.reject_streak:
            self._stats.fallback = 1
            logger.warning("voice.speaker_fallback")
            out += self._passive()
        return out

    def _settle(self, seg: _Segment, accept: bool) -> list[Frame]:
        """Kararı yalnızca bu parçaya uygular: listenin başından bu parçanın kareleri (kabulde iletilir, retle düşer)
        ve aradaki numarasız kareler (iletilir) çıkar; arkadaki parçanın ilk karesinde durur."""
        out: list[Frame] = []
        while self._held and self._held[0][0] in (seg.id, None):
            tag, frame = self._held.pop(0)
            if accept or tag is None:
                out.append(frame)
        self._open.remove(seg)
        return out

    def _passive(self) -> list[Frame]:
        """Kapı görüşme boyunca geçirgen: tutulan her şey sırasıyla iletilir."""
        out = [f for _, f in self._held]
        self._held, self._open, self._state = [], [], _State.PASSIVE
        return out


def _ms(audio: bytes | bytearray, rate: int) -> float:
    return len(audio) / 2 / rate * 1000
