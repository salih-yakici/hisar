"""voice-worker (SES S5, ADR-088 eki; S6b): toplu transkripsiyon ve analiz, sesli görüşme analizi (DBOS). Çalıştır:
python -m apps.voice_service.worker

voice-service imajı ve ayarları; nesne deposuna kendi kullanıcısıyla (`voice-worker`: yalnızca toplu iş kayıtları).
Kuyruklar `voice-batch` ve `voice-call` kurum başına bölümlü, global eşzamanlılık `voice_batch_concurrency` (GPU
sohbetle paylaşılır).
Aynı süreçte toplu iş ve sesli görüşme metni saklama, ses tasarlama adaylarının temizliği (zamanlanmış).
`/metrics` iç portta.
"""
from __future__ import annotations

import asyncio
import signal

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.voice_service.config import get_voice_settings
from apps.voice_service.dependencies import batch_objects, build_speech
from hisar_core import durable, metrics
from hisar_core.crypto import Crypto, make_crypto
from hisar_core.db import make_engine
from hisar_core.jobs import Queue, Schedule
from hisar_core.limits import Limit, load_defaults
from hisar_core.log import configure_logging
from modules.inference.adapters.litellm_chat import LiteLLMChat
from modules.inference.adapters.toml_catalog import catalog
from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_directory import PgTenantIds
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_tenant_guard import PgTenantGuard
from modules.voice.adapters.pg_batches import PgBatchStore
from modules.voice.adapters.pg_calls import PgCallLog
from modules.voice.adapters.pg_library import PgDesignCandidates
from modules.voice.contract import BATCH_APP, BATCH_QUEUE, CALL_QUEUE
from modules.voice.services.batch_retention import BatchRetention
from modules.voice.services.batch_service import BatchRunner
from modules.voice.services.call_service import CallAnalyzer, CallRetention
from modules.voice.services.design_service import DesignRetention
from modules.voice.workflows import batch, call


def _voice_crypto(legacy: str | None) -> Crypto:
    """Toplu ses ve görüşme anahtarının şifresi: kasada transit `voice-batch` (SG F1.7)."""
    crypto = make_crypto("voice-batch", legacy)
    if crypto is None:
        raise RuntimeError("VOICE_BATCH_KEY_SECRET ya da kasa gerekli")
    return crypto


async def main() -> None:
    configure_logging("voice-worker")
    settings = get_voice_settings()
    if not settings.voice_batch_key_secret:
        raise RuntimeError("voice-worker: VOICE_BATCH_KEY_SECRET gerekli (SES S5)")
    defaults = load_defaults(settings.limits_file)
    engine = make_engine()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    limits = PgTenantLimits(sessions, defaults)
    http = httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=settings.speech_timeout_s)
    objects, bucket = batch_objects(settings)
    store = PgBatchStore(sessions, PgAuditLog)
    keys = LiteLLMApiKeys(http, PgTenantGuard(sessions))
    strong = catalog(settings.models_file, settings.model_backend).name("strong")
    batch.bind(BatchRunner(store, objects, build_speech(settings, http, limits, sessions),
                           LiteLLMChat(http, settings.batch_analysis_timeout_s),
                           strong,
                           keys.authenticate, _voice_crypto(settings.voice_batch_key_secret), limits))
    call_log = PgCallLog(sessions)
    call.bind(CallAnalyzer(call_log, LiteLLMChat(http, settings.batch_analysis_timeout_s), strong, keys.authenticate,
                           _voice_crypto(settings.voice_batch_key_secret), limits))
    retention = BatchRetention(PgTenantIds(sessions), store, objects, limits)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    with metrics.serve(settings.metrics_port):
        await durable.launch(BATCH_APP, engine,
                             [Queue(BATCH_QUEUE, global_concurrency=defaults[Limit.VOICE_BATCH_CONCURRENCY],
                                    partition_concurrency=1),
                              Queue(CALL_QUEUE, global_concurrency=defaults[Limit.VOICE_BATCH_CONCURRENCY],
                                    partition_concurrency=1)],
                             [Schedule("voice.batch_retention", "20 3 * * *", retention.run),
                              Schedule("voice.call_retention", "40 3 * * *",
                                       CallRetention(PgTenantIds(sessions), call_log, limits).run),
                              Schedule("voice.design_retention", "*/15 * * * *",
                                       DesignRetention(PgTenantIds(sessions), PgDesignCandidates(sessions),
                                                       objects).run)])
        try:
            await stop.wait()
        finally:
            await durable.shutdown()
            await http.aclose()
            await bucket.aclose()
            await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
