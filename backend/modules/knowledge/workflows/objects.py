"""Doküman nesnesi süpürmesi (docs/02 › Silme davranışı), knowledge modülü. Periyodik, idempotent.

Kiracı kiracı, her kiracının verisi kendi RLS bağlamında: DB'de karşılığı olmayan (doküman silinmiş) ya da yarım
yüklenmiş / artık gereksiz eski sürüm nesneleri silinir. Takılı iş kurtarma ve yeniden kuyruğa koyma DBOS'undur
(H17); diğer modüllerin saklama işleri kendi iş akışlarında (`modules/<modül>/`; ingest-worker yalnızca bağlar).
"""
from __future__ import annotations

import logging
from uuid import UUID

from modules.knowledge.ports import ObjectStore, TenantDirectory, TenantJobScope

log = logging.getLogger("hisar.sweeper")


class DocumentObjectSweep:
    def __init__(self, directory: TenantDirectory, scope: TenantJobScope, store: ObjectStore) -> None:
        self._dir, self._scope, self._store = directory, scope, store

    async def run(self) -> int:
        deleted = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                deleted += await self._sweep_tenant(tenant_id)
            except Exception:  # noqa: BLE001 — bir kiracının hatası diğerlerini durdurmaz
                log.warning("sweeper.tenant_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if deleted:
            log.info("sweeper.done", extra={"orphan_objects": deleted})
        return deleted

    async def _sweep_tenant(self, tenant_id: UUID) -> int:
        objects = await self._store.document_objects(tenant_id)
        if not objects:
            return 0
        async with self._scope(tenant_id) as jobs:
            existing = await jobs.existing(list(objects))
        doomed: list[str] = []
        for document_id, (_collection, keys) in objects.items():
            state = existing.get(document_id)
            if state is None:
                doomed += keys                                   # doküman silinmiş
                continue
            version, status = state
            for key in keys:
                v = _version_of(key)
                if v is None or v > version or (v < version and status == "ready"):
                    doomed.append(key)                           # yarım yükleme ya da artık gereksiz eski sürüm
        if doomed:
            await self._store.delete(doomed)
        return len(doomed)


def _version_of(key: str) -> int | None:
    last = key.rsplit("/", 1)[-1]
    return int(last[1:]) if last.startswith("v") and last[1:].isdigit() else None
