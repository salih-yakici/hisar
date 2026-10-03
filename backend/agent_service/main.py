from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker

from agent_service.api import chat, health
from hisar_core import errors, metrics
from agent_service.config import get_agent_settings
from hisar_core.config import docs_urls
from hisar_core.db import make_engine
from hisar_core.limits import load_defaults
from hisar_core.log import configure_logging


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`transport` yalnızca testlerde sahte LiteLLM vermek için."""
    settings = get_agent_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Kısıt dosyası hatalıysa servis başlamaz (docs/11)
        app.state.limit_defaults = load_defaults(settings.limits_file)
        engine = make_engine()
        app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with httpx.AsyncClient(
                base_url=settings.litellm_base_url,
                timeout=settings.litellm_timeout_s,
                transport=transport,
            ) as client:
                app.state.http = client
                with metrics.serve(settings.metrics_port):
                    yield
        finally:
            await engine.dispose()

    app = FastAPI(title="Hisar agent-service", lifespan=lifespan, **docs_urls(settings.expose_api_docs))
    errors.install(app, "agent-service", settings.metrics_port)
    app.include_router(health.router)
    app.include_router(chat.router)
    return app


configure_logging("agent-service")  # yalnızca uvicorn giriş noktası; testler create_app() kullanır
app = create_app()
