"""Sesli görüşme kaydı ve saklaması (SES S6, S6b; ADR-089 ek 3).

`CallRecorder` (voice-service iç ucu): voice-agent'ın özetini platformun metin tavanlarıyla doğrular, üst veri ve
turları yazar. `CallRetention` (voice-worker, zamanlanmış): kurumun `voice_call_retention_days` süresi dolan
görüşmelerinin turlarını ve analiz metnini siler, kiracı kiracı. İçerik loglanmaz.
"""
from __future__ import annotations

import logging
from uuid import UUID

from hisar_core.limits import Limit
from modules.platform.contract import TenantDirectory, TenantLimits
from modules.voice.domain.calls import parse_summary
from modules.voice.ports import CallLog

log = logging.getLogger("hisar.voice")


class CallRecorder:
    def __init__(self, calls: CallLog, limits: TenantLimits) -> None:
        self._calls, self._limits = calls, limits

    async def record(self, tenant_id: UUID, actor: str, body: dict) -> UUID:
        turns_max = await self._limits.get(tenant_id, Limit.VOICE_CALL_TURNS_MAX)
        chars_max = await self._limits.get(tenant_id, Limit.VOICE_CALL_TRANSCRIPT_CHARS)
        return await self._calls.record(tenant_id, actor, parse_summary(body, turns_max, chars_max))


class CallRetention:
    def __init__(self, directory: TenantDirectory, calls: CallLog, limits: TenantLimits) -> None:
        self._dir, self._calls, self._limits = directory, calls, limits

    async def run(self) -> int:
        purged = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                days = await self._limits.get(tenant_id, Limit.VOICE_CALL_RETENTION_DAYS)
                purged += await self._calls.purge_transcripts(tenant_id, max(days, 1))
            except Exception:  # noqa: BLE001 — bir kiracının hatası diğerlerini durdurmaz
                log.warning("voice.call_retention_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if purged:
            log.info("voice.call_retention", extra={"purged": purged})
        return purged
