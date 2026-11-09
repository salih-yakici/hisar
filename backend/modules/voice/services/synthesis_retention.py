"""Seslendirme kaydı saklama (SES S4b): `voice_syntheses` kurumun `voice_synthesis_retention_days` süresinden eski
satırları silinir. Zamanlanmış iş (ingest-worker bağlar), kiracı kiracı ve her biri kendi RLS bağlamında. Filigran
sesin içinde kalır; kayıt silinse de iz okunur (yalnızca süresi yakın kayıt eşleşmesi kalmaz)."""
from __future__ import annotations

import logging

from hisar_core.limits import Limit
from modules.platform.contract import TenantDirectory, TenantLimits
from modules.voice.ports import SynthesisLog

log = logging.getLogger("hisar.voice")


class SynthesisRetention:
    def __init__(self, directory: TenantDirectory, syntheses: SynthesisLog, limits: TenantLimits) -> None:
        self._dir, self._syntheses, self._limits = directory, syntheses, limits

    async def run(self) -> int:
        purged = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                days = await self._limits.get(tenant_id, Limit.VOICE_SYNTHESIS_RETENTION_DAYS)
                if days > 0:
                    purged += await self._syntheses.purge(tenant_id, days)
            except Exception:  # noqa: BLE001 — bir kiracının hatası diğerlerini durdurmaz
                log.warning("voice.retention_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if purged:
            log.info("voice.retention", extra={"purged": purged})
        return purged
