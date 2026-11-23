"""rag-service süreci (knowledge; M2: `apps/` bileşimi): arama uçları `modules/knowledge`'da."""
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from uuid import UUID

import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.rag_service.config import get_rag_settings
from apps.rag_service.dependencies import WORKFLOW_CLASSES, build_public_api, build_reranker, build_search_service
from hisar_core import durable, errors, metrics
from hisar_core.config import docs_urls
from hisar_core.db import make_engine
from hisar_core.limits import Limit, load_defaults
from hisar_core.log import configure_logging
from hisar_core.objectstore import S3Bucket, S3Config
from hisar_core.org_token import OrgTokenVerifier
from hisar_core.redis_client import redis_from_url
from modules.knowledge.api import health, public, search
from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_tenant_guard import PgTenantGuard

log = logging.getLogger("hisar.rag")


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`transport` yalnızca testlerde sahte LiteLLM vermek için."""
    settings = get_rag_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        if not all(settings.service_tokens().values()):
            raise RuntimeError("RAG_TOKEN_PORTAL / RAG_TOKEN_AGENT / RAG_TOKEN_RUNS tanımlı değil (make env-sync)")
        app.state.limit_defaults = load_defaults(settings.limits_file)
        if not settings.documents_store_secret or not settings.rag_redis_url:
            raise RuntimeError("DOCUMENTS_STORE_SECRET (rag-docs) ve RAG_REDIS_URL tanımlı değil (infra/.env, M2)")
        engine = make_engine()
        app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
        app.state.jobs_client = durable.make_client(instances=WORKFLOW_CLASSES)
        app.state.redis = redis_from_url(settings.rag_redis_url, decode_responses=True)
        app.state.documents_bucket = S3Bucket(S3Config(settings.objectstore_endpoint, settings.documents_store_user,
                                                       settings.documents_store_secret, settings.objectstore_secure),
                                              settings.documents_bucket)
        limits = PgTenantLimits(app.state.sessions, app.state.limit_defaults)

        async def upload_ceiling(tenant_id: UUID) -> int:
            return await limits.get(tenant_id, Limit.DOCUMENT_MAX_BYTES)
        try:
            async with httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=settings.litellm_short_timeout_s,
                                         transport=transport) as client:
                app.state.http = client
                app.state.reranker = build_reranker(settings, client)
                if settings.reranker == "none":
                    log.warning("search.reranker_disabled")     # docs/04: yerelde beklenen durum
                app.state.api_keys = LiteLLMApiKeys(client, PgTenantGuard(app.state.sessions))
                app.state.org_tokens = OrgTokenVerifier(        # SG F2: realm başına JWKS önbelleği
                    client, public_url=settings.keycloak_public_url,
                    internal_url=settings.keycloak_internal_url or settings.keycloak_public_url)
                app.state.upload_ceiling = upload_ceiling
                app.state.rag_api = build_public_api(app.state, settings)
                with metrics.serve(settings.metrics_port):
                    yield
        finally:
            await app.state.documents_bucket.aclose()
            await app.state.redis.aclose()
            app.state.jobs_client.destroy()
            await engine.dispose()

    app = FastAPI(title="Hisar rag-service", lifespan=lifespan, **docs_urls(expose=settings.expose_api_docs))
    app.state.service_tokens = settings.service_tokens()        # uçların bağımlılıkları (modules/knowledge/api)
    app.state.search_service = build_search_service
    errors.install(app, "rag-service", settings.metrics_port)
    app.include_router(health.router)
    app.include_router(search.router)
    app.include_router(public.router)                          # genel RAG API'si (M2 adım 6)
    return app


configure_logging("rag-service")  # yalnızca uvicorn giriş noktası; testler create_app() kullanır
app = create_app()
