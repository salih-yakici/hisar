"""Toplu iş saklama (SES S5): kurumun `voice_batch_retention_days` süresinden önce biten işler ve 24 saati geçen
taslaklar — önce ses ve transkript nesne deposundan, sonra satırlar. Zamanlanmış iş (voice-worker), kiracı kiracı."""
from __future__ import annotations

import logging

from hisar_core.limits import Limit
from modules.platform.contract import TenantDirectory, TenantLimits
from modules.voice.ports import AudioObjects, BatchStore

log = logging.getLogger("hisar.voice")


class BatchRetention:
    def __init__(self, directory: TenantDirectory, store: BatchStore, objects: AudioObjects,
                 limits: TenantLimits) -> None:
        self._dir, self._store, self._objects, self._limits = directory, store, objects, limits

    async def run(self) -> int:
        purged = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                days = await self._limits.get(tenant_id, Limit.VOICE_BATCH_RETENTION_DAYS)
                for batch_id, keys in await self._store.expired(tenant_id, max(days, 1)):
                    if keys:
                        await self._objects.delete(keys)
                    await self._store.purge(tenant_id, batch_id)
                    purged += 1
            except Exception:  # noqa: BLE001 — bir kiracının hatası diğerlerini durdurmaz
                log.warning("voice.batch_retention_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if purged:
            log.info("voice.batch_retention", extra={"purged": purged})
        return purged
