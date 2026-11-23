"""ingest-worker: DBOS işçisi (docs/01, ANAYASA §8; H17). Çalıştır: python -m apps.ingest_worker.main

Kuyruk `ingest` (kiracı başına bölümlü) ve zamanlanmış işler: knowledge (alma, nesne süpürmesi), connections (araç
kataloğu gömmesi), conversations (soru konuları, saklama), sandbox (nesne süpürmesi). Kuyruktaki iş ve kurtarma
DBOS'un; `/metrics` iç portta (sağlık denetimi de oradan).
"""
from __future__ import annotations

import asyncio
import signal

from apps.ingest_worker.config import get_ingest_settings
from apps.ingest_worker.dependencies import max_jobs, wire
from hisar_core import durable, metrics
from hisar_core.jobs import Queue
from hisar_core.log import configure_logging
from hisar_core.processes import INGEST_APP
from modules.knowledge.contract import INGEST_QUEUE
from modules.knowledge.workflows import ingest


async def main() -> None:
    configure_logging("ingest-worker")
    settings = get_ingest_settings()
    wired = wire(settings)
    ingest.bind(wired.ingest, wired.audit)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    with metrics.serve(settings.metrics_port):
        # Tek eşzamanlı indeksleme (global, docs/11: GPU sohbetle paylaşılır); kiracı başına bölüm adaleti sağlar
        await durable.launch(INGEST_APP, wired.engine,
                             [Queue(INGEST_QUEUE, global_concurrency=max_jobs(settings), partition_concurrency=1)],
                             wired.schedules)
        try:
            await stop.wait()
        finally:
            await durable.shutdown()
            wired.jobs.destroy()
            await wired.http.aclose()
            for bucket in wired.buckets:
                await bucket.aclose()
            await wired.engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
