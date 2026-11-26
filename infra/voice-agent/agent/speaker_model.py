"""Konuşmacı doğrulamanın (KV, ADR-089 ek 6) model, sayaç ve gözlemci parçaları; kapı `agent/speaker.py`'de.

- Model: 3D-Speaker CAM++ (sherpa-onnx `SpeakerEmbeddingExtractor`), süreçte tek yükleme (kilit + `to_thread`, sonuç
  saklanır); iz hesabı süreç semaforuyla sınırlı (`VOICE_AGENT_SPEAKER_WORKERS`).
- `SpeakerStats`: görüşme başına içeriksiz sayaçlar ve 10 dilimlik puan sayımı (kalıcı tanı ölçüsü); görüşme kaydına
  gitmez, ayrı log satırı.
- `GateObserver`: kapı hattayken Pipecat gözlemcileri VAD karelerini kapının çıkışında görür (reddedilen konuşma
  gecikme ve konuşma süresine girmez). Pipecat'in gözlemci uzantı noktası (`BaseObserver`), bileşimle.
"""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np
from loguru import logger
from pipecat.frames.frames import UserSpeakingFrame, VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame
from pipecat.observers.base_observer import BaseObserver, FramePushed
from pipecat.processors.frame_processor import FrameProcessor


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


class Manager(Protocol):
    """sherpa-onnx `SpeakerEmbeddingManager`'ın kullandığımız yüzü (kosinüs; aynı ad ikinci kez eklenmez)."""

    def add(self, name: str, embedding: list[float] | list[list[float]]) -> bool: ...

    def score(self, name: str, embedding: list[float]) -> float: ...

    def remove(self, name: str) -> bool: ...


def new_manager(dim: int) -> Manager:
    import sherpa_onnx
    return sherpa_onnx.SpeakerEmbeddingManager(dim)


_loaded = False
_model: Embedder | None = None
_model_lock = asyncio.Lock()
_workers: asyncio.Semaphore | None = None


async def load_speaker_model(path: str, loader: Callable[[str], Embedder] = SherpaEmbedder) -> Embedder | None:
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
    görüşme kaydına (voice-service) gitmez, `finish_call` ayrı log satırı yazar."""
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


VAD_FRAMES = (VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame, UserSpeakingFrame)


class GateObserver(BaseObserver):
    """Kapı hattayken bir Pipecat gözlemcisini sarar: VAD karelerinde iç gözlemciye yalnızca kapının ittiği itiş
    (kapının düşürdüğü kare hiç ulaşmaz), öteki karelerde yalnızca ilk itiş (Pipecat'in kendi tekilleştirmesi,
    `data.first_push`) iletilir; öteki kancalar olduğu gibi aktarılır."""

    def __init__(self, inner: BaseObserver, gate: FrameProcessor, **kwargs: Any) -> None:
        super().__init__(observe_every_push=True, **kwargs)
        self.inner, self._gate = inner, gate

    async def setup(self, task_manager) -> None:
        await super().setup(task_manager)
        await self.inner.setup(task_manager)

    async def cleanup(self) -> None:
        await self.inner.cleanup()
        await super().cleanup()

    async def on_push_frame(self, data: FramePushed) -> None:
        if isinstance(data.frame, VAD_FRAMES):
            if data.source is self._gate:
                await self.inner.on_push_frame(data)
        elif data.first_push:
            await self.inner.on_push_frame(data)

    async def on_process_frame(self, data) -> None:
        await self.inner.on_process_frame(data)

    async def on_processor_setup(self, data) -> None:
        await self.inner.on_processor_setup(data)

    async def on_pipeline_started(self) -> None:
        await self.inner.on_pipeline_started()
