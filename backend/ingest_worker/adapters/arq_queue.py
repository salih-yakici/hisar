"""Süpürücünün yeniden kuyruğa atması: portal-api ile aynı iş kimliği (hisar_core.documents.jobs)."""
from __future__ import annotations

from uuid import UUID

from arq.connections import ArqRedis

from hisar_core.documents.jobs import INGEST_FUNCTION, ingest_job_id


class ArqQueue:
    def __init__(self, redis: ArqRedis) -> None:
        self._r = redis

    async def enqueue(self, tenant_id: UUID, document_id: UUID, version: int) -> None:
        await self._r.enqueue_job(INGEST_FUNCTION, str(tenant_id), str(document_id), version,
                                  _job_id=ingest_job_id(document_id, version))
