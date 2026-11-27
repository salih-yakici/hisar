"""voice-service süreci (voice; ADR-088): genel ses API'si, uçlar `modules/voice`'ta."""
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from uuid import UUID

import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.voice_service.config import get_voice_settings
from apps.voice_service.dependencies import (
    build_batches,
    build_call_outcomes,
    build_calls,
    build_speech,
    model_names,
)
from hisar_core import errors, metrics
from hisar_core.config import docs_urls
from hisar_core.db import make_engine
from hisar_core.limits import Limit, load_defaults
from hisar_core.log import configure_logging
from hisar_core.org_token import OrgTokenVerifier
from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_tenant_guard import PgTenantGuard
from modules.voice.api import batches, health, internal, public

log = logging.getLogger("hisar.voice")


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`transport` yalnızca testlerde sahte LiteLLM vermek için."""
    settings = get_voice_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        engine = make_engine()
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        limits = PgTenantLimits(sessions, load_defaults(settings.limits_file))

        async def stt_ceiling(tenant_id: UUID) -> int:
            return await limits.get(tenant_id, Limit.STT_FILE_MAX_BYTES)
        try:
            async with httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=settings.litellm_short_timeout_s,
                                         transport=transport) as client:
                app.state.api_keys = LiteLLMApiKeys(client, PgTenantGuard(sessions))
                app.state.org_tokens = OrgTokenVerifier(        # SG F2: sesli görüşmede kişinin belirteci
                    client, public_url=settings.keycloak_public_url,
                    internal_url=settings.keycloak_internal_url or settings.keycloak_public_url)
                app.state.speech = build_speech(settings, client, limits, sessions)
                app.state.models = model_names(settings)
                app.state.stt_ceiling = stt_ceiling
                app.state.batches, closers = build_batches(settings, sessions, limits)   # sır yoksa None (503)
                app.state.calls, call_closers = build_calls(settings, sessions, limits)  # görüşme kaydı (S6, S6b)
                app.state.call_outcomes = build_call_outcomes(sessions, limits)            # görüşme sonucu (GS)
                closers = [*closers, *call_closers]
                available = app.state.speech.availability()
                if not (available.stt or available.tts):
                    log.warning("voice.roles_missing")       # yerelde beklenen: stt / tts rolü yok, uçlar 503
                try:
                    with metrics.serve(settings.metrics_port):
                        yield
                finally:
                    for close in closers:
                        await close()
        finally:
            await engine.dispose()

    app = FastAPI(title="Hisar voice-service", lifespan=lifespan, **docs_urls(expose=settings.expose_api_docs))
    errors.install(app, "voice-service", settings.metrics_port)
    app.include_router(health.router)
    app.include_router(public.router)
    app.include_router(batches.router)
    app.include_router(internal.router)
    return app


configure_logging("voice-service")  # yalnızca uvicorn giriş noktası; testler create_app() kullanır
app = create_app()
