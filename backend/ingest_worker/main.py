"""ingest-worker: Arq işçisi (docs/01). Çalıştır: arq ingest_worker.main.WorkerSettings"""
from __future__ import annotations

from uuid import UUID

from arq import Retry, cron
from arq.connections import RedisSettings

from hisar_core.documents.jobs import INGEST_FUNCTION
from hisar_core.log import configure_logging, request_id_var, tenant_id_var
from ingest_worker.config import get_ingest_settings
from ingest_worker.dependencies import max_jobs, wire
from ingest_worker.services.ingest_service import RetryLater

settings = get_ingest_settings()


async def startup(ctx: dict) -> None:
    configure_logging("ingest-worker")
    ctx["wired"] = wire(settings, ctx["redis"])


async def shutdown(ctx: dict) -> None:
    wired = ctx.get("wired")
    if wired is not None:
        await wired.http.aclose()
        for bucket in wired.buckets:
            await bucket.aclose()
        await wired.engine.dispose()


async def ingest_document(ctx: dict, tenant_id: str, document_id: str, version: int) -> str:
    request_id_var.set(ctx.get("job_id"))            # log satırı iş kimliğini taşır
    tenant_id_var.set(tenant_id)
    try:
        outcome = await ctx["wired"].ingest.process(UUID(tenant_id), UUID(document_id), version)
    except RetryLater as exc:
        raise Retry(defer=exc.delay_s) from None
    return outcome.value


ingest_document.__name__ = INGEST_FUNCTION          # iş adı sözleşmedir (hisar_core.documents.jobs)


async def sweep(ctx: dict) -> None:
    await ctx["wired"].sweeper.run()


async def tool_catalog(ctx: dict) -> None:
    """Araç kataloğu gömmesi (ADR-048): dakikada bir, gömmesi olmayan araçlar."""
    await ctx["wired"].tool_catalog.run()


async def question_topics(ctx: dict) -> None:
    """Gece 03:15: soru konuları (ADR-033); yalnızca açan kurumlar."""
    await ctx["wired"].question_topics.run()


class WorkerSettings:
    functions = [ingest_document]
    cron_jobs = [cron(sweep, minute=set(range(0, 60, 5)), run_at_startup=True, unique=True),
                 cron(tool_catalog, run_at_startup=True, unique=True, timeout=600),
                 cron(question_topics, hour=3, minute=15, unique=True, timeout=3600)]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = max_jobs(settings)
    max_tries = settings.max_attempts + 1
    job_timeout = 1800
    keep_result = 0          # sonuç tutulmaz: süpürücü aynı iş kimliğini yeniden kuyruğa atabilsin
