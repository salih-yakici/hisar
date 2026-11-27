"""webhook-worker (ADR-048; H17): webhook teslimi, DBOS işçisi. Çalıştır: python -m apps.agent_service.webhook_worker

agent-service imajı. Teslim yalnızca çıkış vekilinden (webhook-egress); deneme takvimi iş akışının dayanıklı
uykusuyla. `/metrics` iç portta (sağlık denetimi de oradan).
"""
from __future__ import annotations

import asyncio

from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.agent_service.config import get_agent_settings
from apps.agent_service.wiring.webhooks import build_webhook_deliverer, build_webhook_notifier, webhook_jobs_client
from hisar_core import durable
from hisar_core.db import make_engine
from hisar_core.jobs import Queue
from hisar_core.limits import load_defaults
from hisar_core.log import configure_logging
from hisar_core.processes import WEBHOOK_APP
from modules.harness.contract import WEBHOOK_QUEUE
from modules.harness.workflows.webhook import WebhookWorkflows

WORKER_JOBS = 10          # aynı anda teslim (G/Ç beklemesi)


async def main() -> None:
    configure_logging("webhook-worker")
    settings = get_agent_settings()
    engine = make_engine()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    deliverer = build_webhook_deliverer(sessions, load_defaults(settings.limits_file), settings)
    jobs = webhook_jobs_client()                      # görüşme sonucu olayı (ADR-100): teslim kaydı + teslim işi
    notifier = build_webhook_notifier(sessions, jobs)

    async def cleanup() -> None:
        await deliverer.aclose()
        jobs.destroy()
    await durable.run_worker(WEBHOOK_APP, engine, [Queue(WEBHOOK_QUEUE, worker_concurrency=WORKER_JOBS)],
                             metrics_port=settings.metrics_port, instances=[WebhookWorkflows(deliverer, notifier)],
                             cleanup=cleanup)


if __name__ == "__main__":
    asyncio.run(main())
