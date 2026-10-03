"""IngestQueue'nun Arq uygulaması. İş adı ve kimliği ingest-worker ile sözleşmedir."""
from __future__ import annotations

from uuid import UUID

from arq.connections import ArqRedis

from hisar_core.errors import AppError

INGEST_FUNCTION = "ingest_document"
QUEUE_KEY = "arq:queue"


def job_id(document_id: UUID, version: int) -> str:
    return f"ingest:{document_id}:{version}"


class ArqIngestQueue:
    def __init__(self, redis: ArqRedis) -> None:
        self._r = redis

    async def enqueue(self, tenant_id: UUID, document_id: UUID, version: int) -> None:
        try:
            # Aynı iş kimliği zaten kuyruktaysa Arq None döner: ikinci kopya oluşmaz (idempotent)
            await self._r.enqueue_job(INGEST_FUNCTION, str(tenant_id), str(document_id), version,
                                      _job_id=job_id(document_id, version))
        except OSError as exc:
            raise AppError("queue_unavailable", 502, f"Kuyruk hatası: {type(exc).__name__}") from None

    async def positions(self, jobs: list[tuple[UUID, int]]) -> dict[tuple[UUID, int], int]:
        if not jobs:
            return {}
        async with self._r.pipeline(transaction=False) as pipe:
            for document_id, version in jobs:
                pipe.zrank(QUEUE_KEY, job_id(document_id, version))
            ranks = await pipe.execute()
        return {job: rank + 1 for job, rank in zip(jobs, ranks) if rank is not None}
