"""voice-worker (SES S5, ADR-088 eki; S6b): toplu transkripsiyon ve analiz, sesli görüşme analizi (DBOS). Çalıştır:
python -m apps.voice_service.worker

voice-service imajı ve ayarları; nesne deposuna kendi kullanıcısıyla (`voice-worker`: yalnızca toplu iş kayıtları).
Kuyruklar `voice.batch` ve `voice.call` kurum başına bölümlü, global eşzamanlılık `voice_batch_concurrency` (GPU
sohbetle paylaşılır).
Aynı süreçte toplu iş ve sesli görüşme metni saklama, ses tasarlama adaylarının temizliği (zamanlanmış).
`/metrics` iç portta.
"""
from __future__ import annotations

import asyncio

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.voice_service.config import get_voice_settings
from apps.voice_service.dependencies import batch_objects, build_call_analysis, build_speech, voice_crypto
from hisar_core import durable
from hisar_core.db import make_engine
from hisar_core.jobs import Queue, Schedule
from hisar_core.limits import Limit, load_defaults
from hisar_core.log import configure_logging
from modules.guard.adapters.storage_masker import StorageMasker
from modules.inference.adapters.litellm_chat import LiteLLMChat
from modules.inference.adapters.toml_catalog import catalog
from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_directory import PgTenantIds
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_tenant_guard import PgTenantGuard
from modules.voice.adapters.pg_batches import PgBatchStore
from modules.voice.adapters.pg_library import PgDesignCandidates
from modules.voice.contract import BATCH_APP, BATCH_QUEUE, CALL_QUEUE
from modules.voice.services.batch_retention import BatchRetention
from modules.voice.services.batch_service import BatchRunner
from modules.voice.services.call_service import CallAnalyzer, CallRetention
from modules.voice.services.design_service import DesignRetention
from modules.voice.workflows.batch import BatchWorkflows
from modules.voice.workflows.call import CallWorkflows


async def main() -> None:
    configure_logging("voice-worker")
    settings = get_voice_settings()
    crypto = voice_crypto(settings)                     # kasada transit; kasasız VOICE_BATCH_KEY_SECRET
    if crypto is None:
        raise RuntimeError("voice-worker: kasa ya da VOICE_BATCH_KEY_SECRET gerekli (SES S5)")
    defaults = load_defaults(settings.limits_file)
    engine = make_engine()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    limits = PgTenantLimits(sessions, defaults)
    http = httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=settings.speech_timeout_s)
    objects, bucket = batch_objects(settings)
    store = PgBatchStore(sessions, PgAuditLog)
    keys = LiteLLMApiKeys(http, PgTenantGuard(sessions))
    strong = catalog(settings.models_file, settings.model_backend).name("strong")
    call_log, timezones, masker, close_jobs = build_call_analysis(settings, sessions, StorageMasker)  # ADR-100, KS
    # İş akışı örnekleri launch'tan önce, bağımlılıkları kurucuda (ADR-096)
    workflows = [BatchWorkflows(BatchRunner(store, objects, build_speech(settings, http, limits, sessions),
                                            LiteLLMChat(http, settings.batch_analysis_timeout_s), strong,
                                            keys.authenticate, crypto, limits)),
                 CallWorkflows(CallAnalyzer(call_log, LiteLLMChat(http, settings.batch_analysis_timeout_s), strong,
                                            keys.authenticate, crypto, limits, timezones, masker))]
    retention = BatchRetention(PgTenantIds(sessions), store, objects, limits)

    async def cleanup() -> None:
        await http.aclose()
        await bucket.aclose()
        await close_jobs()

    await durable.run_worker(BATCH_APP, engine,
                             [Queue(BATCH_QUEUE, global_concurrency=defaults[Limit.VOICE_BATCH_CONCURRENCY],
                                    partition_concurrency=1),
                              Queue(CALL_QUEUE, global_concurrency=defaults[Limit.VOICE_BATCH_CONCURRENCY],
                                    partition_concurrency=1)],
                             [Schedule("voice.batch_retention", "20 3 * * *", retention.run),
                              Schedule("voice.call_retention", "40 3 * * *",
                                       CallRetention(PgTenantIds(sessions), call_log, limits).run),
                              Schedule("voice.design_retention", "*/15 * * * *",
                                       DesignRetention(PgTenantIds(sessions), PgDesignCandidates(sessions),
                                                       objects).run)],
                             metrics_port=settings.metrics_port, instances=workflows, cleanup=cleanup)


if __name__ == "__main__":
    asyncio.run(main())
