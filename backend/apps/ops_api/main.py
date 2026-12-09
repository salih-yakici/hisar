"""Operatör konsolu süreci (ADR-029): `uvicorn apps.ops_api.main:app` — ops ana makinesinde, ayrı konteyner.

Müşteri portal-api'siyle aynı paket (sağlama servisi ve repository'ler ortak) ama ayrı süreç: Keycloak kurum
yönetimi sırrı, hisar_ops rolü ve operatör realm'i istemcisi yalnızca burada yüklenir.
"""
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine

from apps.ops_api.api import guard, ops, templates, voice_lexicon, wait_phrases
from apps.ops_api.config import get_operator_settings, get_ops_settings
from apps.ops_api.dependencies import build_pricing
from apps.shared.api import health
from apps.shared.http import csrf_guard
from hisar_core import errors, metrics
from hisar_core.config import docs_urls, required
from hisar_core.db import make_engine
from hisar_core.limits import Limit, load_defaults, load_hints
from hisar_core.log import configure_logging
from hisar_core.redis_client import redis_from_url
from modules.studio.adapters.catalog_files import load_catalog, load_skills

log = logging.getLogger("hisar.ops")


async def _sync_models(http: httpx.AsyncClient, ops_engine: AsyncEngine) -> None:
    """LiteLLM modelleri models.toml + güncel fiyatla (ADR-030 eki). LiteLLM henüz hazır değilse açılış
    durmaz: konsoldan fiyat kaydı ya da make models-sync aynı eşitlemeyi yapar."""
    try:
        added, updated, deleted = await build_pricing(http, ops_engine).sync()
        log.info("models.synced", extra={"added": added, "updated": updated, "deleted": deleted})
    except Exception:
        log.warning("models.sync_failed", exc_info=True)


def create_ops_app(http_transport: httpx.AsyncBaseTransport | None = None, *, sync_models: bool = True) -> FastAPI:
    settings = get_ops_settings()
    missing = [n for n, v in (("KC_OPS_CLIENT_SECRET", settings.kc_ops_client_secret),
                              ("OPS_DATABASE_URL", settings.ops_database_url),
                              ("OPS_REDIS_URL", settings.ops_redis_url),
                              ("LITELLM_MASTER_KEY", settings.litellm_master_key)) if not v]
    if missing:
        raise RuntimeError(f"operatör konsolu için eksik: {', '.join(missing)}")
    if settings.ops_url.startswith("https://") and not settings.session_cookie_secure:
        raise RuntimeError("OPS_URL https iken SESSION_COOKIE_SECURE=true olmalı")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        app.state.limit_defaults = load_defaults(settings.limits_file)
        app.state.limit_hints = load_hints(settings.limits_file)
        # Şablon kataloğu (SK): yerleşik şablonlar ve skill'ler; hatalı dosya açılışı durdurur (portal-api ile aynı)
        app.state.catalog = load_catalog(settings.catalog_dir, app.state.limit_defaults[Limit.TOOLS_PER_ASSISTANT])
        app.state.skills = load_skills(settings.catalog_dir / "skills")
        app.state.app_engine = make_engine()                          # hisar_app: sağlama (kurum bağlamında)
        app.state.ops_engine = make_engine(settings.ops_database_url)  # hisar_ops: dizin + sayılar
        app.state.redis = redis_from_url(required(settings.ops_redis_url, "OPS_REDIS_URL"), decode_responses=True)
        app.state.ops_oidc = None
        try:
            async with httpx.AsyncClient(timeout=get_operator_settings().ops_http_timeout_s,
                                         transport=http_transport) as client:
                app.state.http = client
                if sync_models:
                    await _sync_models(client, app.state.ops_engine)
                with metrics.serve(settings.metrics_port):
                    yield
        finally:
            await app.state.redis.aclose()
            await app.state.app_engine.dispose()
            await app.state.ops_engine.dispose()

    app = FastAPI(title="Hisar ops-api", lifespan=lifespan, dependencies=[Depends(csrf_guard(frozenset[str](), ()))],
                  **docs_urls(expose=settings.expose_api_docs))
    errors.install(app, "ops-api", settings.metrics_port)
    app.include_router(health.router)
    app.include_router(ops.auth_router)
    app.include_router(ops.router)
    app.include_router(templates.router)
    app.include_router(voice_lexicon.router)
    app.include_router(wait_phrases.router)
    app.include_router(guard.router)
    return app


configure_logging("ops-api")
app = create_ops_app()
