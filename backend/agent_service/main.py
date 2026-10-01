from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from agent_service.api import chat, health
from hisar_core import errors
from hisar_core.config import get_settings


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """`transport` yalnızca testlerde sahte LiteLLM vermek için."""
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(
            base_url=settings.litellm_base_url,
            timeout=settings.litellm_timeout_s,
            transport=transport,
        ) as client:
            app.state.http = client
            yield

    app = FastAPI(title="Hisar agent-service", lifespan=lifespan)
    errors.install(app)
    app.include_router(health.router)
    app.include_router(chat.router)
    return app


app = create_app()
