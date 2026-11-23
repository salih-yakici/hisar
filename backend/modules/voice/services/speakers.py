"""Kurum sesinin modelin kayıt defterinde bulunmasını sağlar (ADR-088 eki, S4a): seslendirmeden önce ad defterde
yoksa (ilk kullanım, GPU diski silinmiş) örnek nesne deposundan okunup yüklenir. Defter listesi süreç başına
`ttl_s` saniye önbellekte. Geri çekmede defterden silinir; silinemezse kapı yine veritabanındaki durumdur."""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from uuid import UUID

from hisar_core.errors import AppError
from modules.inference.contract import SpeakerRegistry
from modules.voice.ports import AudioObjects

log = logging.getLogger("hisar.voice")


class SpeakerSync:
    def __init__(self, registry: SpeakerRegistry | None, objects: AudioObjects, ttl_s: float = 60.0,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._registry, self._objects, self._ttl, self._clock = registry, objects, ttl_s, clock
        self._names: set[str] = set()
        self._at: float | None = None

    @property
    def available(self) -> bool:
        """Modelin kayıt defteri var mı (yoksa örnekli sesler seslendirilemez; yerel kurulum)."""
        return self._registry is not None

    async def ensure(self, engine_voice: str, sample_key: str | None, voice_id: UUID) -> None:
        """Kurum sesi: örnek kurumun nesne deposundan."""
        if await self._present(engine_voice):
            return
        audio = await self._objects.get(sample_key) if sample_key else None
        if audio is None:
            raise AppError("voice_unavailable", 409, "Bu sesin örnek kaydı bulunamadı; sesi yeniden oluştur")
        await self._upload(engine_voice, audio, str(voice_id))

    async def ensure_preset(self, engine_voice: str, audio: bytes) -> None:
        """Hazır ses: örnek katalogdan (yapay ya da rızası alınmış kayıt)."""
        if not await self._present(engine_voice):
            await self._upload(engine_voice, audio, f"katalog:{engine_voice}")

    def _required_registry(self) -> SpeakerRegistry:
        if self._registry is None:
            raise AppError("speech_disabled", 503,
                           "Bu ses bu kurulumda seslendirilemez (ses modelinin kayıt defteri yok)")
        return self._registry

    async def _present(self, engine_voice: str) -> bool:
        registry = self._required_registry()
        if engine_voice in self._names and self._at is not None and self._clock() - self._at < self._ttl:
            return True
        self._names, self._at = await registry.names(), self._clock()
        return engine_voice in self._names

    async def _upload(self, engine_voice: str, audio: bytes, consent: str) -> None:
        await self._required_registry().upload(engine_voice, audio, "sample.wav", "audio/wav", consent=consent)
        self._names.add(engine_voice)

    async def forget(self, engine_voice: str | None) -> None:
        if self._registry is None or not engine_voice:
            return
        self._names.discard(engine_voice)
        try:
            await self._registry.delete(engine_voice)
        except AppError:
            log.warning("voice.registry_delete_failed")     # kapı veritabanında; defterdeki ad kullanılmaz
