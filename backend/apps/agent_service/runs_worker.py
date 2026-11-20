"""runs-worker (ADR-048; H20 adım 7b): arka plan koşuları (`/v1/runs` ve thread koşuları), DBOS işçisi. Çalıştır:
python -m apps.agent_service.runs_worker

agent-service imajı, aynı yapılandırma; kopya sayısı ölçeklenebilir (her kopyanın `DBOS__VMID`'i ayrı; iş tek
yürütücüde, düşen kopyanın işi kurtarılır). Aynı süreçte harness kayıtlarının saklama işi (zamanlanmış), webhook
teslim işlerinin kuyruğa konması ve harness'in olay tüketicileri (thread silme, H20 adım 8c). Webhook teslimi
webhook-worker'da. `/metrics` iç portta (sağlık denetimi de oradan).
"""
from __future__ import annotations

import os

os.environ["LANGSMITH_TRACING"] = "false"          # LangChain bulut izleme ASLA (veri yurt dışına çıkmaz)
os.environ["LANGCHAIN_TRACING_V2"] = "false"

import asyncio  # noqa: E402
import signal  # noqa: E402
from types import SimpleNamespace  # noqa: E402

import httpx  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker  # noqa: E402

from apps.agent_service.config import get_agent_settings  # noqa: E402
from apps.agent_service.dependencies import (  # noqa: E402
    build_file_store,
    build_marketplace_source,
    build_run_service,
    build_runner,
    build_sandbox,
    build_scaling,
)
from hisar_core import durable, metrics  # noqa: E402
from hisar_core.config import get_settings  # noqa: E402
from hisar_core.crypto import make_crypto  # noqa: E402
from hisar_core.db import (
    dynamic_credentials,
    make_engine,  # noqa: E402
)
from hisar_core.jobs import Queue, Schedule  # noqa: E402
from hisar_core.limits import load_defaults  # noqa: E402
from hisar_core.log import configure_logging  # noqa: E402
from modules.harness.adapters.catalog_files import load_harness, load_mcp_hints  # noqa: E402
from modules.harness.adapters.checkpointer import TenantCheckpointers, conninfo  # noqa: E402
from modules.harness.ports import HARNESS_EVENTS_QUEUE, RUNS_APP, RUNS_QUEUE  # noqa: E402
from modules.harness.workflows import events, runs  # noqa: E402, F401 — events: tüketiciler kaydolur
from modules.harness.workflows.retention import HarnessRetention  # noqa: E402
from modules.platform.adapters.pg_directory import PgTenantIds  # noqa: E402
from modules.platform.adapters.pg_limits import PgTenantLimits  # noqa: E402
from modules.studio.adapters.catalog_files import load_skills  # noqa: E402


async def main() -> None:
    configure_logging("runs-worker")
    settings = get_agent_settings()
    if make_crypto("runs-key", settings.runs_key_secret) is None:     # kasada transit; kasasız RUNS_KEY_SECRET
        raise RuntimeError("runs-worker: kasa ya da RUNS_KEY_SECRET gerekli (ADR-048)")
    state = SimpleNamespace(limit_defaults=load_defaults(settings.limits_file),
                            skills=load_skills(settings.catalog_dir / "skills"),
                            harness=load_harness(settings.catalog_dir / "harness" / "system.md"),
                            mcp_hints=load_mcp_hints(settings.catalog_dir / "mcp" / "catalog.yaml"))
    engine = make_engine()
    state.sessions = async_sessionmaker(engine, expire_on_commit=False)
    # ADR-064
    state.checkpointers = TenantCheckpointers(conninfo(get_settings().database_url),
                                              get_settings().checkpoint_pool_max,
                                              dynamic_credentials(get_settings().database_url))
    state.file_store = build_file_store(settings, state.sessions)
    state.marketplace_source = build_marketplace_source(settings, state)
    state.http = httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=settings.litellm_timeout_s)
    state.sandbox_http = httpx.AsyncClient(timeout=60.0)
    state.sandbox = build_sandbox(settings, state.sandbox_http, "sandbox-runs")
    build_scaling(state, settings)
    state.jobs_client = durable.make_client()          # webhook teslim işleri kayıtla aynı transaction'da (H17)
    runs.bind(lambda: build_run_service(state, build_runner(state).handle))   # koşu başına çalıştırıcı
    retention = HarnessRetention(state.sessions, PgTenantIds(state.sessions),
                                 PgTenantLimits(state.sessions, state.limit_defaults),
                                 settings.assistant_run_retention_days)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    with metrics.serve(settings.metrics_port):
        # Bölüm = koşunun thread'i: aynı thread'de koşular sırayla (Agent Protocol `enqueue`, adım 8)
        await durable.launch(RUNS_APP, engine, [Queue(RUNS_QUEUE, worker_concurrency=settings.runs_worker_concurrency,
                                                      partition_concurrency=1),
                                                Queue(HARNESS_EVENTS_QUEUE, worker_concurrency=2)],
                             [Schedule("harness.retention", "*/5 * * * *", retention.run)])
        try:
            await stop.wait()
        finally:
            await durable.shutdown()
            await state.checkpointers.close()
            state.jobs_client.destroy()
            await state.http.aclose()
            await state.sandbox_http.aclose()
            if getattr(state, "redis", None) is not None:
                await state.redis.aclose()
            if state.file_store is not None:
                await state.file_store.aclose()
            await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
