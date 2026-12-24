"""Bağlama: port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4)."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from apps.ingest_worker.adapters.litellm_embedder import LiteLLMEmbedder
from apps.ingest_worker.adapters.no_gauge import NoGauge
from apps.ingest_worker.adapters.vllm_gauge import VllmQueueGauge
from apps.ingest_worker.config import IngestSettings
from apps.ingest_worker.ports import THREAD_EVENT_SUBSCRIPTIONS
from apps.shared.wiring.tenants import PgTenantPresence
from hisar_core import durable
from hisar_core.db import make_engine
from hisar_core.durable import DbosJobs, JobsClient
from hisar_core.jobs import JobEvents, Schedule
from hisar_core.limits import Limit, load_defaults
from hisar_core.objectstore import S3Bucket, S3Config
from modules.connections.contract import WORKFLOW_CLASSES as CONNECTIONS_WORKFLOWS
from modules.connections.services.tool_catalog_job import ToolCatalogJob
from modules.connections.workflows.tool_catalog import PgToolCatalogScope
from modules.conversations.adapters.pg_question_jobs import PgQuestionScope
from modules.conversations.adapters.pg_retention import PgConversationRetentionScope
from modules.conversations.adapters.s3_images import S3ImageStore
from modules.conversations.services.image_sweep import ImageSweep
from modules.conversations.services.question_topics import QuestionTopicsJob, TopicReport, TopicSettings
from modules.conversations.services.retention import ConversationRetention
from modules.harness.contract import WORKFLOW_CLASSES as HARNESS_WORKFLOWS
from modules.inference.adapters.litellm_embeddings import LiteLLMEmbeddings
from modules.inference.adapters.toml_catalog import catalog
from modules.knowledge.adapters.parsers import parse
from modules.knowledge.adapters.pg_jobs import PgTenantJobScope
from modules.knowledge.adapters.s3_documents import S3ObjectStore
from modules.knowledge.contract import WORKFLOW_CLASSES as KNOWLEDGE_WORKFLOWS
from modules.knowledge.services.ingest_service import IngestService, Throttle
from modules.knowledge.workflows.objects import DocumentObjectSweep
from modules.knowledge.workflows.trash import DeletedDocumentPurge
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_directory import PgTenantIds
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.contract import WORKFLOW_CLASSES as PLATFORM_WORKFLOWS
from modules.platform.contract import AuditLogFor
from modules.sandbox.adapters.s3_objects import S3SandboxObjects
from modules.sandbox.workflows.objects import SandboxObjectSweep
from modules.voice.adapters.pg_syntheses import PgSynthesisLog
from modules.voice.services.synthesis_retention import SynthesisRetention

# Kuyruğa koyduğu iş akışları → DBOS sınıfı (ADR-096; tests/test_workflow_wiring.py)
WORKFLOW_CLASSES = {**CONNECTIONS_WORKFLOWS, **HARNESS_WORKFLOWS, **KNOWLEDGE_WORKFLOWS, **PLATFORM_WORKFLOWS}


@dataclass
class Wired:
    engine: AsyncEngine
    http: httpx.AsyncClient
    ingest: IngestService
    schedules: list[Schedule]
    buckets: tuple[S3Bucket, ...]
    audit: AuditLogFor                       # iş akışının transaction'larında denetim kaydı (platform sözleşmesi)
    jobs: JobsClient                          # olaylar veriyle aynı transaction'da (thread silme, H20 adım 8c)


def wire(settings: IngestSettings) -> Wired:
    if not settings.system_ingest_key:
        raise RuntimeError("SYSTEM_INGEST_KEY tanımlı değil (make ingest-key, docs/05)")
    if not settings.documents_store_secret:
        raise RuntimeError("DOCUMENTS_STORE_SECRET tanımlı değil (ingest kullanıcısı, infra/.env)")
    defaults = load_defaults(settings.limits_file)
    engine = make_engine()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    jobs = durable.make_client(instances=WORKFLOW_CLASSES)

    def thread_events(session: AsyncSession) -> JobEvents:
        return JobEvents(DbosJobs(session, jobs), THREAD_EVENT_SUBSCRIPTIONS)
    http = httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=settings.litellm_timeout_s)
    s3 = S3Config(settings.objectstore_endpoint, settings.documents_store_user, settings.documents_store_secret,
                  settings.objectstore_secure)
    buckets = (S3Bucket(s3, settings.documents_bucket), S3Bucket(s3, settings.sandbox_bucket),
               S3Bucket(s3, settings.conversations_bucket))
    store, images = S3ObjectStore(buckets[0]), S3ImageStore(buckets[2])     # resim: süpürme kullanıcısı (GR K8)
    gauge = VllmQueueGauge(http, settings.vllm_metrics_url) if settings.vllm_metrics_url else NoGauge()
    throttle = Throttle(batch_size=defaults[Limit.EMBED_BATCH_SIZE], pause_ms=defaults[Limit.EMBED_BATCH_PAUSE_MS],
                        pause_queue_depth=defaults[Limit.INGEST_PAUSE_QUEUE_DEPTH])
    models = catalog(settings.models_file, settings.model_backend)
    model = models.model("embedding")
    embedder = LiteLLMEmbedder(LiteLLMEmbeddings(http, settings.system_ingest_key, model.name,
                                                 models.dimensions()), model)
    directory, limits = PgTenantIds(sessions), PgTenantLimits(sessions, defaults)
    ingest = IngestService(PgTenantJobScope(sessions, PgAuditLog), store, embedder, gauge, limits, throttle,
                           parse)
    topics = QuestionTopicsJob(directory, PgQuestionScope(sessions), embedder, TopicSettings(
        timedelta(days=settings.question_retention_days), settings.question_topic_min_people,
        settings.question_topic_similarity, embed_batch=defaults[Limit.EMBED_BATCH_SIZE]))
    retention_scope = PgConversationRetentionScope(sessions, thread_events)
    schedules = [
        Schedule("knowledge.sweep_objects", "*/5 * * * *",
                 DocumentObjectSweep(directory, PgTenantJobScope(sessions, PgAuditLog), store).run),
        Schedule("knowledge.purge_deleted", "25 * * * *",
                 DeletedDocumentPurge(directory, PgTenantJobScope(sessions, PgAuditLog), limits).run),
        Schedule("connections.embed_tools", "* * * * *",
                 ToolCatalogJob(directory, PgToolCatalogScope(sessions), embedder).run),
        Schedule("conversations.question_topics", "15 3 * * *", _count(topics.run)),
        Schedule("conversations.retention", "*/5 * * * *",
                 ConversationRetention(directory, retention_scope, limits, images=images).run),
        # Olaylı silmenin emniyet ağı (GR K6, K8, K9): saklama + 1 gün payı saatlik tur için yeterli; tur bütün
        # `images/` önekini listeler
        Schedule("conversations.sweep_images", "50 * * * *",
                 ImageSweep(directory, PgTenantPresence(sessions), images, retention_scope, limits).run),
        Schedule("sandbox.sweep_objects", "*/5 * * * *",
                 SandboxObjectSweep(directory, S3SandboxObjects(buckets[1]), limits).run),
        Schedule("voice.synthesis_retention", "40 3 * * *",
                 SynthesisRetention(directory, PgSynthesisLog(sessions), limits).run),
    ]
    return Wired(engine, http, ingest, schedules, buckets, PgAuditLog, jobs)


def _count(run: Callable[[], Awaitable[TopicReport]]) -> Callable[[], Awaitable[int]]:
    """Rapor döndüren işi sayı döndürene çevirir: DBOS'a yalnızca sayı yazılır (§2)."""
    async def counted() -> int:
        report = await run()
        return report.topics
    return counted


def max_jobs(settings: IngestSettings) -> int:
    """Tek eşzamanlı indeksleme işi (global, docs/11): GPU sohbetle paylaşılır."""
    return load_defaults(settings.limits_file)[Limit.CONCURRENT_INGEST_JOBS]
