"""Idempotency anahtarı saklama (docs/03, platform modülü): zamanlanmış iş (apps.portal_api.main).

Kiracı kiracı, her biri kendi RLS bağlamında; bir kiracının hatası diğerlerini durdurmaz.
"""
from __future__ import annotations

import logging

from modules.platform.ports import PlatformScope, TenantDirectory

log = logging.getLogger("hisar.platform")


class IdempotencyRetention:
    def __init__(self, directory: TenantDirectory, scope: PlatformScope) -> None:
        self._dir, self._scope = directory, scope

    async def run(self) -> int:
        purged = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                async with self._scope(tenant_id) as uow:
                    purged += await uow.idempotency.purge_expired()
            except Exception:  # noqa: BLE001
                log.warning("idempotency.purge_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if purged:
            log.info("idempotency.purged", extra={"keys": purged})
        return purged
