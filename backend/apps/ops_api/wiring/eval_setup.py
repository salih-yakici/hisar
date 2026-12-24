"""Şablon değerlendirmesi kurulumunun bağlaması (H19): portalın servisleri portal-api kapsayıcısında, kurumun sahibi
adına. Kurum kısa addan (`eval_setup_service`) ya da ölçüm anahtarından (`eval_mode_service`, AKK K8)."""
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from apps.ops_api.config import get_operator_settings, get_ops_settings
from apps.ops_api.dependencies import WORKFLOW_CLASSES
from apps.ops_api.views.eval_setup_service import EvalSetupService
from apps.shared.adapters.studio_collection_usage import StudioCollectionUsage
from apps.shared.wiring.catalog import assistant_roles, get_model_catalog
from apps.shared.wiring.transaction import tenant_scope
from hisar_core import durable
from hisar_core.config import required
from hisar_core.db import make_engine
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit, load_defaults
from hisar_core.objectstore import S3Bucket, S3Config
from hisar_core.ratelimit import RedisRateLimiter
from hisar_core.redis_client import redis_from_url
from modules.knowledge.adapters.dbos_ingest_queue import DbosIngestQueue
from modules.knowledge.adapters.s3_raw import S3ObjectStore
from modules.knowledge.services.collection_archive import CollectionArchive
from modules.knowledge.services.collections_service import CollectionsService
from modules.knowledge.services.documents_service import DocumentsService
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
from modules.platform.adapters.pg_signup_directory import PgTenantDirectory
from modules.platform.adapters.pg_tenant_guard import PgTenantGuard
from modules.platform.services.api_keys import ApiKeysService
from modules.studio.adapters.catalog_files import load_catalog, load_skills
from modules.studio.services.archive import AssistantArchive
from modules.studio.services.definitions import AssistantDefinitionsService
from modules.studio.services.publishing import AssistantPublishingService


@asynccontextmanager
async def eval_setup_service(slug: str, operator: str) -> AsyncGenerator[tuple[EvalSetupService, Principal] | None]:
    """Kurulum servisi ve kurumun sahibi olarak operatör; kurum yoksa None. Kaynaklar çıkışta kapanır."""
    engine = make_engine()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    entry = await PgTenantDirectory(sessions).by_org_alias(slug)
    if entry is None:
        await engine.dispose()
        yield None
        return
    try:
        async with _opened(sessions, entry.tenant_id, operator) as found:
            yield found
    finally:
        await engine.dispose()


@asynccontextmanager
async def eval_mode_service(key: str, operator: str) -> AsyncGenerator[tuple[EvalSetupService, Principal]]:
    """Ölçüm anahtarının kurumunda kurulum servisi ve operatör: anahtar LiteLLM'e kendisiyle sorulur
    (`LiteLLMApiKeys`, doğrudan geçit ADR-009; master anahtar bu istemciye verilmez). Geçersiz anahtar `AppError`;
    kaynaklar çıkışta kapanır."""
    s = get_ops_settings()
    engine = make_engine()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with httpx.AsyncClient(base_url=s.litellm_base_url,
                                     timeout=get_operator_settings().ops_http_timeout_s) as http:
            tenant_id = (await LiteLLMApiKeys(http, PgTenantGuard(sessions)).authenticate(key)).tenant_id
        async with _opened(sessions, tenant_id, operator) as found:
            yield found
    finally:
        await engine.dispose()


@asynccontextmanager
async def _opened(sessions: async_sessionmaker[AsyncSession], tenant_id: UUID,
                  operator: str) -> AsyncGenerator[tuple[EvalSetupService, Principal]]:
    """Kurumda kurulum servisi ve kurumun sahibi olarak operatör; motoru çağıran kapatır (en sonda)."""
    s = get_ops_settings()
    admin_token = required(s.litellm_admin_token, "LITELLM_ADMIN_TOKEN")    # kaynak açılmadan, hiçbir şey kurulmadan
    defaults = load_defaults(s.limits_file)
    jobs = durable.make_client(instances=WORKFLOW_CLASSES)
    redis = redis_from_url(s.redis_url, decode_responses=True)
    bucket = S3Bucket(S3Config(s.objectstore_endpoint, s.documents_store_user, s.documents_store_secret or "",
                               s.objectstore_secure), s.documents_bucket)
    state = SimpleNamespace(sessions=sessions, limit_defaults=defaults, jobs_client=jobs)
    try:
        async with httpx.AsyncClient(timeout=get_operator_settings().ops_http_timeout_s) as http:
            scope, store, limiter = tenant_scope(state), S3ObjectStore(bucket), RedisRateLimiter(redis)
            skills = load_skills(s.catalog_dir / "skills")
            # yönetim çağrısı geçitten kendi belirteciyle (F1.8; portal-api'de ana anahtar yok)
            admin = LiteLLMAdmin(http, base_url=s.litellm_admin_url, master_key=admin_token, models=get_model_catalog())
            svc = EvalSetupService(
                CollectionsService(scope), DocumentsService(scope, store, DbosIngestQueue(jobs), limiter),
                AssistantDefinitionsService(scope, load_catalog(s.catalog_dir, defaults[Limit.TOOLS_PER_ASSISTANT]),
                                            skills, assistant_models=assistant_roles(get_model_catalog())),
                AssistantPublishingService(scope, skills),
                ApiKeysService(scope, admin, limiter), AssistantArchive(scope),
                CollectionArchive(scope, store, StudioCollectionUsage(scope)))
            yield svc, Principal(tenant_id, Actor.USER, operator, Role.OWNER, ())
    finally:
        await bucket.aclose()
        await redis.aclose()
        jobs.destroy()
