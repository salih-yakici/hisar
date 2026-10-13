"""runs-worker (ADR-048): `/v1/runs` arka plan çalıştırmaları, Arq işçisi (H20'ye kadar, H17 K1).

Çalıştır: arq agent_service.runs_worker.WorkerSettings. agent-service imajı, aynı yapılandırma; kopya sayısı
ölçeklenebilir (iş atomik alınır, aynı çalıştırma iki kez yürümez). Aynı süreçte DBOS da açılır: harness kayıtlarının
saklama işi (zamanlanmış) ve webhook teslim işlerinin kuyruğa konması. Webhook teslimi webhook-worker'da.
"""
from __future__ import annotations

import os

os.environ["LANGSMITH_TRACING"] = "false"          # LangChain bulut izleme ASLA (veri yurt dışına çıkmaz)
os.environ["LANGCHAIN_TRACING_V2"] = "false"

from types import SimpleNamespace  # noqa: E402

import httpx  # noqa: E402
from arq.connections import RedisSettings  # noqa: E402
from arq.worker import func  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker  # noqa: E402

from agent_service.adapters.arq_runs import RUN_FUNCTION, RUNS_QUEUE  # noqa: E402
from agent_service.adapters.catalog_files import load_harness, load_mcp_hints  # noqa: E402
from agent_service.adapters.checkpointer import TenantCheckpointers, conninfo  # noqa: E402
from agent_service.config import get_agent_settings  # noqa: E402
from agent_service.dependencies import (  # noqa: E402
    build_file_store,
    build_run_service,
    build_runner,
    build_sandbox,
    build_scaling,
)
from agent_service.services.run_service import booted_now  # noqa: E402
from agent_service.workflows.harness.retention import HarnessRetention  # noqa: E402
from hisar_core import durable  # noqa: E402
from hisar_core.assistants import load_skills  # noqa: E402
from hisar_core.config import get_settings  # noqa: E402
from hisar_core.db import make_engine  # noqa: E402
from hisar_core.jobs import Schedule  # noqa: E402
from hisar_core.limits import load_defaults  # noqa: E402
from hisar_core.log import configure_logging, request_id_var, tenant_id_var  # noqa: E402
from modules.platform.adapters.pg_directory import PgTenantIds  # noqa: E402
from modules.platform.adapters.pg_limits import PgTenantLimits  # noqa: E402

settings = get_agent_settings()
JOB_TIMEOUT_S = 1800
RUNS_APP = "hisar-runs"                                # DBOS uygulama adı: harness saklama işi


async def startup(ctx: dict) -> None:
    configure_logging("runs-worker")
    state = SimpleNamespace(limit_defaults=load_defaults(settings.limits_file), run_tasks={}, booted_at=booted_now(),
                            skills=load_skills(settings.catalog_dir / "skills"),
                            harness=load_harness(settings.catalog_dir / "harness" / "system.md"),
                            mcp_hints=load_mcp_hints(settings.catalog_dir / "mcp" / "catalog.yaml"))
    state.engine = make_engine()
    state.sessions = async_sessionmaker(state.engine, expire_on_commit=False)
    state.checkpointers = TenantCheckpointers(conninfo(get_settings().database_url))   # ADR-064
    state.file_store = build_file_store(settings, state.sessions)
    state.http = httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=settings.litellm_timeout_s)
    state.sandbox_http = httpx.AsyncClient(timeout=60.0)
    state.sandbox = build_sandbox(settings, state.sandbox_http)
    build_scaling(state, settings)
    if getattr(state, "run_queue", None) is None:
        raise RuntimeError("runs-worker: AGENT_REDIS_URL ve RUNS_KEY_SECRET gerekli (ADR-048)")
    state.jobs_client = durable.make_client()          # webhook teslim işleri kayıtla aynı transaction'da (H17)
    retention = HarnessRetention(state.sessions, PgTenantIds(state.sessions),
                                 PgTenantLimits(state.sessions, state.limit_defaults),
                                 settings.assistant_run_retention_days)
    await durable.launch(RUNS_APP, state.engine, schedules=[Schedule("harness.retention", "*/5 * * * *",
                                                                     retention.run)])
    ctx["state"] = state


async def shutdown(ctx: dict) -> None:
    state = ctx.get("state")
    if state is None:
        return
    await durable.shutdown()
    await state.checkpointers.close()
    state.jobs_client.destroy()
    await state.http.aclose()
    await state.sandbox_http.aclose()
    await state.redis.aclose()
    if state.file_store is not None:
        await state.file_store.aclose()
    await state.engine.dispose()


async def execute_run(ctx: dict, payload: dict) -> str:
    request_id_var.set(ctx.get("job_id"))
    tenant_id_var.set(payload.get("tenant_id"))
    state = ctx["state"]
    runner = build_runner(state)                       # çalıştırma başına (istek bağlamı örnekte tutulur)
    return await build_run_service(state, runner.handle).execute_queued(payload)


class WorkerSettings:
    functions = [func(execute_run, name=RUN_FUNCTION)]
    queue_name = RUNS_QUEUE
    redis_settings = RedisSettings.from_dsn(settings.agent_redis_url or "redis://localhost")
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = 4
    job_timeout = JOB_TIMEOUT_S
    keep_result = 0
    max_tries = 1                                      # yarım kalan çalıştırma yeniden yürütülmez (interrupted)
