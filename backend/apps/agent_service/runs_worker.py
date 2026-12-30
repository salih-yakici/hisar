"""runs-worker (ADR-048; H20 adım 7b): arka plan koşuları (`/v1/runs` ve thread koşuları), DBOS işçisi. Çalıştır:
python -m apps.agent_service.runs_worker

agent-service imajı, aynı yapılandırma; kopya sayısı ölçeklenebilir (her kopyanın `DBOS__VMID`'i ayrı; iş tek
yürütücüde, düşen kopyanın işi kurtarılır). Aynı süreçte harness kayıtlarının saklama işi (zamanlanmış), webhook
teslim işlerinin kuyruğa konması ve harness'in olay tüketicileri (thread silme, H20 adım 8c). Webhook teslimi
webhook-worker'da. `/metrics` iç portta (sağlık denetimi de oradan).
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.agent_service.config import get_agent_settings
from apps.agent_service.dependencies import WORKFLOW_CLASSES, build_runner
from apps.agent_service.wiring.infra import (
    build_file_store,
    build_guard_tokens,
    build_image_reader,
    build_marketplace_source,
    build_presentation,
    build_run_detail,
    build_run_service,
    build_sandbox,
    build_scaling,
    build_web_search,
    sandbox_http,
)
from hisar_core import durable
from hisar_core.config import get_settings, required
from hisar_core.crypto import make_crypto
from hisar_core.db import (
    make_engine,
    vault_credentials,
)
from hisar_core.jobs import Queue, Schedule
from hisar_core.limits import load_defaults
from hisar_core.log import configure_logging
from hisar_core.processes import RUNS_APP
from modules.harness.adapters.catalog_files import load_harness
from modules.harness.adapters.tenant_checkpointers import TenantCheckpointers, conninfo
from modules.harness.contract import HARNESS_EVENTS_QUEUE, RUNS_QUEUE
from modules.harness.services.code_session import drain
from modules.harness.workflows.events import HarnessEvents
from modules.harness.workflows.retention import HarnessRetention
from modules.harness.workflows.runs import RunWorkflows
from modules.inference.adapters.toml_catalog import catalog
from modules.platform.adapters.pg_directory import PgTenantIds
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.studio.adapters.catalog_files import load_skills


async def main() -> None:
    configure_logging("runs-worker")
    settings = get_agent_settings()
    if make_crypto("runs-key", settings.runs_key_secret) is None:     # kasada transit; kasasız RUNS_KEY_SECRET
        raise RuntimeError("runs-worker: kasa ya da RUNS_KEY_SECRET gerekli (ADR-048)")
    state = SimpleNamespace(limit_defaults=load_defaults(settings.limits_file),
                            skills=load_skills(settings.catalog_dir / "skills"),
                            harness=load_harness(settings.catalog_dir / "harness" / "system.md"))
    engine = make_engine()
    state.sessions = async_sessionmaker(engine, expire_on_commit=False)
    # ADR-064
    state.checkpointers = TenantCheckpointers(conninfo(required(get_settings().database_url, "DATABASE_URL")),
                                              get_settings().checkpoint_pool_max,
                                              vault_credentials(get_settings().database_url),
                                              embedding_dims=catalog(settings.models_file,
                                                                     settings.model_backend).dimensions())
    state.file_store = build_file_store(settings, state.sessions)
    state.image_reader = build_image_reader(settings, state)                 # GR; sır yoksa None
    state.marketplace_source = build_marketplace_source(settings, state)
    state.http = httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=settings.litellm_timeout_s)
    state.sandbox_http = sandbox_http(settings)
    state.sandbox = build_sandbox(settings, state.sandbox_http, "sandbox-runs")
    state.guard_tokens = build_guard_tokens("runs-worker")                     # KS; kasa yoksa None
    build_web_search(settings, state)                                          # WA; kurulumda kapalıysa None
    state.run_details = build_run_detail(settings, state.http, state.sessions)     # KAY; kurulumda kapalıysa None
    state.presentation = build_presentation(settings, state.http, "runs-worker")   # SM; kurulumda kapalıysa None
    build_scaling(state, settings)
    state.jobs_client = durable.make_client(instances=WORKFLOW_CLASSES)   # webhook işleri kayıtla aynı transaction'da
    # İş akışı örnekleri launch'tan önce (ADR-096): koşu başına çalıştırıcı; harness olay tüketicileri
    workflows = [RunWorkflows(lambda: build_run_service(state, build_runner(state).handle)), HarnessEvents()]
    retention = HarnessRetention(state.sessions, PgTenantIds(state.sessions),
                                 PgTenantLimits(state.sessions, state.limit_defaults),
                                 settings.assistant_run_retention_days)

    async def cleanup() -> None:
        await drain()                                    # süren kaydet + kapat işleri (CAK)
        await state.checkpointers.close()
        state.jobs_client.destroy()
        await state.http.aclose()
        await state.sandbox_http.aclose()
        if state.web_http is not None:
            await state.web_http.aclose()
        if getattr(state, "redis", None) is not None:
            await state.redis.aclose()
        if state.file_store is not None:
            await state.file_store.aclose()
        if getattr(state, "images_bucket", None) is not None:
            await state.images_bucket.aclose()

    # Bölüm = koşunun thread'i: aynı thread'de koşular sırayla (Agent Protocol `enqueue`, adım 8)
    await durable.run_worker(RUNS_APP, engine,
                             [Queue(RUNS_QUEUE, worker_concurrency=settings.runs_worker_concurrency,
                                    partition_concurrency=1),
                              Queue(HARNESS_EVENTS_QUEUE, worker_concurrency=settings.harness_events_worker_jobs)],
                             [Schedule("harness.retention", "*/5 * * * *", retention.run)],
                             metrics_port=settings.metrics_port, instances=workflows, cleanup=cleanup)


if __name__ == "__main__":
    asyncio.run(main())
