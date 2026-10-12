"""Bağlama: port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

import httpx
from arq.connections import ArqRedis
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from hisar_core.db import make_engine
from hisar_core.limits import Limit, load_defaults
from hisar_core.models import catalog
from hisar_core.objectstore import S3Bucket, S3Config
from ingest_worker.adapters.arq_queue import ArqQueue
from ingest_worker.adapters.gauges import NoGauge, VllmQueueGauge
from ingest_worker.adapters.litellm_embedder import LiteLLMEmbedder
from ingest_worker.adapters.pg_jobs import PgLimits, PgTenantDirectory, PgTenantJobScope
from ingest_worker.adapters.pg_questions import PgQuestionScope
from ingest_worker.adapters.s3_store import S3ObjectStore
from ingest_worker.config import IngestSettings
from ingest_worker.services.ingest_service import IngestService, Throttle
from ingest_worker.services.question_topics import QuestionTopicsJob, TopicSettings
from ingest_worker.services.sweeper import Sweeper
from ingest_worker.services.tool_catalog import ToolCatalogJob


@dataclass
class Wired:
    engine: AsyncEngine
    http: httpx.AsyncClient
    ingest: IngestService
    sweeper: Sweeper
    question_topics: QuestionTopicsJob
    tool_catalog: ToolCatalogJob
    buckets: tuple[S3Bucket, ...]


def wire(settings: IngestSettings, redis: ArqRedis) -> Wired:
    if not settings.system_ingest_key:
        raise RuntimeError("SYSTEM_INGEST_KEY tanımlı değil (make ingest-key, docs/05)")
    if not settings.documents_store_secret:
        raise RuntimeError("DOCUMENTS_STORE_SECRET tanımlı değil (ingest kullanıcısı, infra/.env)")
    defaults = load_defaults(settings.limits_file)
    engine = make_engine()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    http = httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=settings.litellm_timeout_s)
    scope = PgTenantJobScope(sessions)
    s3 = S3Config(settings.objectstore_endpoint, settings.documents_store_user, settings.documents_store_secret,
                  settings.objectstore_secure)
    buckets = (S3Bucket(s3, settings.documents_bucket), S3Bucket(s3, settings.sandbox_bucket))
    store = S3ObjectStore(*buckets)
    gauge = VllmQueueGauge(http, settings.vllm_metrics_url) if settings.vllm_metrics_url else NoGauge()
    throttle = Throttle(batch_size=defaults[Limit.EMBED_BATCH_SIZE], pause_ms=defaults[Limit.EMBED_BATCH_PAUSE_MS],
                        pause_queue_depth=defaults[Limit.INGEST_PAUSE_QUEUE_DEPTH])
    embedder = LiteLLMEmbedder(http, settings.system_ingest_key,
                               catalog(settings.models_file, settings.model_backend).model("embedding"),
                               settings.embedding_dimensions)
    ingest = IngestService(scope, store, embedder, gauge, PgLimits(sessions, defaults), throttle,
                           settings.max_attempts)
    sweeper = Sweeper(PgTenantDirectory(sessions), scope, store, ArqQueue(redis), settings.max_attempts,
                      timedelta(days=settings.assistant_run_retention_days), PgLimits(sessions, defaults))
    topics = QuestionTopicsJob(PgTenantDirectory(sessions), PgQuestionScope(sessions), embedder, TopicSettings(
        timedelta(days=settings.question_retention_days), settings.question_topic_min_people,
        settings.question_topic_similarity))
    tools = ToolCatalogJob(PgTenantDirectory(sessions), scope, embedder)
    return Wired(engine, http, ingest, sweeper, topics, tools, buckets)


def max_jobs(settings: IngestSettings) -> int:
    """Tek eşzamanlı indeksleme işi (global, docs/11): GPU sohbetle paylaşılır."""
    return load_defaults(settings.limits_file)[Limit.CONCURRENT_INGEST_JOBS]
