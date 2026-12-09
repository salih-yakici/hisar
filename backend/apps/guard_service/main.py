"""guard-service süreci (KS, ADR-104; guard modülü): geçit koruma ucu (LiteLLM Generic Guardrail API) ve iç uçlar
(portal Dene'si, agent-service kuralları) ve dış koruma API'si (`/v1/guard/check`, `/v1/moderations`)."""
from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.guard_service.api import gateway, internal, public
from apps.guard_service.config import get_guard_settings
from apps.guard_service.dependencies import build
from hisar_core import errors, metrics
from hisar_core.config import docs_urls
from hisar_core.db import make_engine
from hisar_core.limits import load_defaults
from hisar_core.log import configure_logging
from hisar_core.redis_client import redis_from_url

log = logging.getLogger("hisar.guard")


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`transport` yalnızca testlerde (sahte LiteLLM)."""
    settings = get_guard_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        if not settings.guard_gateway_secret or not all(t[0] for t in settings.service_tokens().values()):
            raise RuntimeError("GUARD_GATEWAY_SECRET / GUARD_TOKEN_PORTAL / GUARD_TOKEN_AGENT / GUARD_TOKEN_RUNS / "
                               "GUARD_TOKEN_OPS tanımlı değil (kasa)")
        if not settings.guard_redis_url:
            raise RuntimeError("GUARD_REDIS_URL tanımlı değil (kasa)")
        if not settings.litellm_admin_token:
            raise RuntimeError("LITELLM_ADMIN_TOKEN tanımlı değil (kasa; litellm-admin geçidi, yargıç anahtarı)")
        engine = make_engine()
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        redis = redis_from_url(settings.guard_redis_url, decode_responses=True)
        try:
            async with httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=settings.litellm_short_timeout_s,
                                         transport=transport) as client:
                app.state.services = build(settings, sessions, redis, client, load_defaults(settings.limits_file))
                with metrics.serve(settings.metrics_port):
                    yield
                await app.state.services.gateway.drain()
        finally:
            await redis.aclose()
            await engine.dispose()

    app = FastAPI(title="Hisar guard-service", lifespan=lifespan, **docs_urls(expose=settings.expose_api_docs))
    app.state.service_tokens = settings.service_tokens()
    app.state.gateway_secrets = settings.gateway_secrets()
    errors.install(app, "guard-service", settings.metrics_port)
    app.include_router(internal.router)
    app.include_router(gateway.router)
    app.include_router(public.router)
    return app


configure_logging("guard-service")  # yalnızca uvicorn giriş noktası; testler create_app() kullanır
app = create_app()
