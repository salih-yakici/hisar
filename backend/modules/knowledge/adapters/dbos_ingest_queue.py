"""IngestQueue'nun DBOS uygulaması: bekleyen indeksleme işlerinin kuyruktaki yeri (H17).

İşin kendisi doküman satırıyla aynı transaction'da `uow.jobs` ile kuyruğa girer; bu adaptör yalnızca okur.
"""
from __future__ import annotations

from uuid import UUID

from dbos import DBOSClient

from hisar_core.errors import AppError
from modules.knowledge.contract import INGEST_QUEUE, ingest_job_id

_SCAN = 10_000          # sıra bundan uzunsa kalan dokümanlarda sıra bilgisi gösterilmez


class DbosIngestQueue:
    def __init__(self, client: DBOSClient) -> None:
        self._client = client

    async def positions(self, jobs: list[tuple[UUID, int]]) -> dict[tuple[UUID, int], int]:
        if not jobs:
            return {}
        try:
            queued = await self._client.list_queued_workflows_async(
                queue_name=INGEST_QUEUE, status="ENQUEUED", limit=_SCAN, load_input=False, load_output=False)
        except Exception as exc:  # noqa: BLE001 — sıra bilgisi yoksa liste yine döner (servis yakalar)
            raise AppError("queue_unavailable", 502, f"Kuyruk hatası: {type(exc).__name__}") from None
        rank = {w.workflow_id: i + 1 for i, w in enumerate(queued)}
        wanted = {ingest_job_id(d, v): (d, v) for d, v in jobs}
        return {job: rank[job_id] for job_id, job in wanted.items() if job_id in rank}
