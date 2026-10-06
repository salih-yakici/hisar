"""Operatör konsolu süreci (ADR-029): `uvicorn portal_api.ops_main:app` — ops ana makinesinde, ayrı konteyner.

Müşteri portal-api'siyle aynı paket (sağlama servisi ve repository'ler ortak) ama ayrı süreç: Keycloak kurum
yönetimi sırrı, hisar_ops rolü ve operatör realm'i istemcisi yalnızca burada yüklenir.
"""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI
from redis.asyncio import Redis

from hisar_core import errors, metrics
from hisar_core.config import docs_urls
from hisar_core.db import make_engine
from hisar_core.limits import load_defaults
from hisar_core.log import configure_logging
from portal_api.api import health, ops
from portal_api.api.security import require_csrf
from portal_api.config import get_ops_settings


def create_ops_app(http_transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    settings = get_ops_settings()
    missing = [n for n, v in (("KC_OPS_CLIENT_SECRET", settings.kc_ops_client_secret),
                              ("KC_ADMIN_CLIENT_SECRET", settings.kc_admin_client_secret),
                              ("OPS_DATABASE_URL", settings.ops_database_url),
                              ("OPS_REDIS_URL", settings.ops_redis_url),
                              ("LITELLM_MASTER_KEY", settings.litellm_master_key)) if not v]
    if missing:
        raise RuntimeError(f"operatör konsolu için eksik: {', '.join(missing)}")
    if settings.ops_url.startswith("https://") and not settings.session_cookie_secure:
        raise RuntimeError("OPS_URL https iken SESSION_COOKIE_SECURE=true olmalı")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.limit_defaults = load_defaults(settings.limits_file)
        app.state.app_engine = make_engine()                          # hisar_app: sağlama (kurum bağlamında)
        app.state.ops_engine = make_engine(settings.ops_database_url)  # hisar_ops: dizin + sayılar
        app.state.redis = Redis.from_url(settings.ops_redis_url, decode_responses=True)
        app.state.ops_oidc = None
        try:
            async with httpx.AsyncClient(timeout=60.0, transport=http_transport) as client:
                app.state.http = client
                with metrics.serve(settings.metrics_port):
                    yield
        finally:
            await app.state.redis.aclose()
            await app.state.app_engine.dispose()
            await app.state.ops_engine.dispose()

    app = FastAPI(title="Hisar ops-api", lifespan=lifespan, dependencies=[Depends(require_csrf)],
                  **docs_urls(settings.expose_api_docs))
    errors.install(app, "ops-api", settings.metrics_port)
    app.include_router(health.router)
    app.include_router(ops.auth_router)
    app.include_router(ops.router)
    return app


configure_logging("ops-api")
app = create_ops_app()
