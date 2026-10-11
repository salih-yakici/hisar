"""Değerlendirme işçisi (ADR-024): portal-api sürecinin içinde Arq işçisi.

Ayrı konteyner yerine aynı süreç: master key yalnızca portal-api'de kalır (security Z4) ve ChatService
aynen kullanılır. İşler G/Ç beklemesi (asistan ve yargıç çağrısı); web isteklerini bloke etmez.
Kuyruk indekslemeden ayrı (arq:eval). Kapanışta yarım kalan iş Arq'ın yeniden denemesiyle sürer; çalıştırıcı
yazılmış soruları atlar.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from uuid import UUID

from arq.connections import ArqRedis
from arq.cron import cron
from arq.worker import Worker, func

from hisar_core.log import request_id_var, tenant_id_var
from portal_api.adapters.arq_eval_queue import EVAL_FUNCTION, EVAL_QUEUE
from portal_api.services.evaluation_service import EvalRecovery, EvalRunner

JOB_TIMEOUT_S = 3 * 3600
log = logging.getLogger("hisar.eval")


async def run_assistant_eval(ctx: dict, tenant_id: str, run_id: str) -> str:
    request_id_var.set(ctx.get("job_id"))
    tenant_id_var.set(tenant_id)
    status = await ctx["runner"].execute(UUID(tenant_id), UUID(run_id))
    return status.value


def _report_crash(task: asyncio.Task) -> None:
    """İşçi görevi beklenmedik biterse (ör. Redis yetkisi) sessiz kalmasın: koşular kuyrukta birikir."""
    if not task.cancelled() and task.exception() is not None:
        log.error("eval_worker.crashed", extra={"error": type(task.exception()).__name__})


async def refresh_tool_catalogs(ctx: dict) -> None:
    """Araç kataloğu (ADR-048): saatte bir, süresi dolan bağlantılar bağlı sistemden yeniden listelenir."""
    refresher = ctx.get("catalog")
    if refresher is not None:
        refreshed, failed = await refresher()
        if refreshed or failed:
            log.info("mcp.catalog_refreshed", extra={"connections": refreshed, "failed": failed})


async def recover_runs(ctx: dict) -> None:
    requeued = await ctx["recovery"].run()
    if requeued:
        log.info("eval.recovered", extra={"runs": requeued})


@contextlib.asynccontextmanager
async def running(runner: EvalRunner, recovery: EvalRecovery, redis_url: str, max_jobs: int,
                  catalog=None) -> AsyncIterator[None]:
    """`catalog`: araç kataloğu yenileyici (kiracılar üzerinde döner; (yenilenen, başarısız))."""
    pool = ArqRedis.from_url(redis_url)            # kendi bağlantısı: işçi kapanırken havuzu kapatır
    worker = Worker([func(run_assistant_eval, name=EVAL_FUNCTION)], queue_name=EVAL_QUEUE, redis_pool=pool,
                    handle_signals=False, max_jobs=max_jobs, job_timeout=JOB_TIMEOUT_S, keep_result=0, max_tries=3,
                    health_check_interval=60, ctx={"runner": runner, "recovery": recovery, "catalog": catalog},
                    # Kuyruktan düşen koşular (Redis yeniden başladı): açılışta ve 5 dakikada bir
                    cron_jobs=[cron(recover_runs, minute=set(range(0, 60, 5)), run_at_startup=True, unique=True),
                               # açılışta da: yeni kurulumda ya da göç sonrası boş katalog hemen dolsun
                               cron(refresh_tool_catalogs, minute=23, run_at_startup=True, unique=True,
                                    timeout=1800)])
    task = asyncio.create_task(worker.main())
    task.add_done_callback(_report_crash)
    try:
        yield
    finally:
        await worker.close()
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task
