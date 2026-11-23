"""ingest-worker: DBOS işçisi (docs/01, ANAYASA §8; H17). Çalıştır: python -m apps.ingest_worker.main

Kuyruk `knowledge.ingest` (kiracı başına bölümlü) ve zamanlanmış işler: knowledge (alma, nesne süpürmesi),
connections (araç kataloğu gömmesi), conversations (soru konuları, saklama), sandbox (nesne süpürmesi). Kuyruktaki iş ve
kurtarma DBOS'un; `/metrics` iç portta (sağlık denetimi de oradan).
"""
from __future__ import annotations

import asyncio

from apps.ingest_worker.config import get_ingest_settings
from apps.ingest_worker.dependencies import max_jobs, wire
from hisar_core import durable
from hisar_core.jobs import Queue
from hisar_core.log import configure_logging
from hisar_core.processes import INGEST_APP
from modules.knowledge.contract import INGEST_QUEUE
from modules.knowledge.workflows.ingest import IngestWorkflows


async def main() -> None:
    configure_logging("ingest-worker")
    settings = get_ingest_settings()
    wired = wire(settings)
    workflows = [IngestWorkflows(wired.ingest, wired.audit)]       # launch'tan önce (ADR-096)

    async def cleanup() -> None:
        wired.jobs.destroy()
        await wired.http.aclose()
        for bucket in wired.buckets:
            await bucket.aclose()

    # Tek eşzamanlı indeksleme (global, docs/11: GPU sohbetle paylaşılır); kiracı başına bölüm adaleti sağlar
    await durable.run_worker(INGEST_APP, wired.engine,
                             [Queue(INGEST_QUEUE, global_concurrency=max_jobs(settings), partition_concurrency=1)],
                             wired.schedules, metrics_port=settings.metrics_port, instances=workflows,
                             cleanup=cleanup)


if __name__ == "__main__":
    asyncio.run(main())
