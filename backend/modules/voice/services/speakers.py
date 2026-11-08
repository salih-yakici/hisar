"""Kurum sesinin modelin kayıt defterinde bulunmasını sağlar (ADR-088 eki, S4a): seslendirmeden önce ad defterde
yoksa (ilk kullanım, GPU diski silinmiş) örnek nesne deposundan okunup yüklenir. Defter listesi süreç başına
`ttl_s` saniye önbellekte. Geri çekmede defterden silinir; silinemezse kapı yine veritabanındaki durumdur."""
from __future__ import annotations

import logging
import time
from uuid import UUID

from hisar_core.errors import AppError
from modules.inference.contract import SpeakerRegistry
from modules.voice.ports import AudioObjects

log = logging.getLogger("hisar.voice")
_OFF = ("speech_unavailable", 503, "Kurum sesi bu kurulumda seslendirilemez (ses modeli kayıt defteri yok)")


class SpeakerSync:
    def __init__(self, registry: SpeakerRegistry | None, objects: AudioObjects, ttl_s: float = 60.0,
                 clock=time.monotonic) -> None:
        self._registry, self._objects, self._ttl, self._clock = registry, objects, ttl_s, clock
        self._names: set[str] = set()
        self._at: float | None = None

    async def ensure(self, engine_voice: str, sample_key: str | None, voice_id: UUID) -> None:
        if self._registry is None:
            raise AppError(*_OFF)
        if engine_voice in self._names and self._at is not None and self._clock() - self._at < self._ttl:
            return
        self._names, self._at = await self._registry.names(), self._clock()
        if engine_voice in self._names:
            return
        audio = await self._objects.get(sample_key) if sample_key else None
        if audio is None:
            raise AppError("voice_unavailable", 409, "Bu sesin örnek kaydı bulunamadı; sesi yeniden oluştur")
        await self._registry.upload(engine_voice, audio, "sample.wav", "audio/wav", consent=str(voice_id))
        self._names.add(engine_voice)

    async def forget(self, engine_voice: str | None) -> None:
        if self._registry is None or not engine_voice:
            return
        self._names.discard(engine_voice)
        try:
            await self._registry.delete(engine_voice)
        except AppError:
            log.warning("voice.registry_delete_failed")     # kapı veritabanında; defterdeki ad kullanılmaz
