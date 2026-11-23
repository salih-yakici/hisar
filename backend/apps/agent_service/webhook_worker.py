"""webhook-worker (ADR-048; H17): webhook teslimi, DBOS işçisi. Çalıştır: python -m apps.agent_service.webhook_worker

agent-service imajı. Teslim yalnızca çıkış vekilinden (webhook-egress); deneme takvimi iş akışının dayanıklı
uykusuyla. `/metrics` iç portta (sağlık denetimi de oradan).
"""
from __future__ import annotations

import asyncio
import signal
from types import SimpleNamespace

from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.agent_service.config import get_agent_settings
from apps.agent_service.dependencies import build_webhook_deliverer
from hisar_core import durable, metrics
from hisar_core.db import make_engine
from hisar_core.jobs import Queue
from hisar_core.limits import load_defaults
from hisar_core.log import configure_logging
from hisar_core.processes import WEBHOOK_APP
from modules.harness.contract import WEBHOOK_QUEUE
from modules.harness.workflows import webhook

WORKER_JOBS = 10          # aynı anda teslim (G/Ç beklemesi)


async def main() -> None:
    configure_logging("webhook-worker")
    settings = get_agent_settings()
    engine = make_engine()
    state = SimpleNamespace(sessions=async_sessionmaker(engine, expire_on_commit=False),
                            limit_defaults=load_defaults(settings.limits_file))
    deliverer = build_webhook_deliverer(state, settings)
    webhook.bind(deliverer)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    with metrics.serve(settings.metrics_port):
        await durable.launch(WEBHOOK_APP, engine, [Queue(WEBHOOK_QUEUE, worker_concurrency=WORKER_JOBS)])
        try:
            await stop.wait()
        finally:
            await durable.shutdown()
            await deliverer.aclose()
            await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
