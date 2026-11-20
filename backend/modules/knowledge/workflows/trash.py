"""Silinenler süpürmesi (YT3 K12 c), knowledge modülü. Zamanlanmış iş (ingest-worker bağlar, DBOS zamanlayıcısı),
idempotent: kiracı kiracı, her biri kendi RLS bağlamında, kurumun `deleted_retention_days` süresini aşan dokümanlar
kalıcı silinir (parçalar aynı işlemde, denetim kaydıyla). Ham dosyaları nesne süpürmesi toplar (karşılığı kalmayan
nesne, `objects.py`)."""
from __future__ import annotations

import logging

from hisar_core.limits import Limit
from modules.knowledge.ports import TenantDirectory, TenantJobScope, TenantLimits

log = logging.getLogger("hisar.sweeper")


class DeletedDocumentPurge:
    def __init__(self, directory: TenantDirectory, scope: TenantJobScope, limits: TenantLimits) -> None:
        self._dir, self._scope, self._limits = directory, scope, limits

    async def run(self) -> int:
        purged = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                days = await self._limits.get(tenant_id, Limit.DELETED_RETENTION_DAYS)
                async with self._scope(tenant_id) as jobs:
                    purged += await jobs.purge_deleted(days)
            except Exception:  # noqa: BLE001 — bir kiracının hatası diğerlerini durdurmaz
                log.warning("sweeper.trash_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if purged:
            log.info("sweeper.trash", extra={"purged_documents": purged})
        return purged
