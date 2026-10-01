from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.responses import StreamingResponse

from agent_service.gateway import CallerKey, Gateway
from hisar_core import errors
from hisar_core.config import get_settings
from hisar_core.errors import AppError

ASSISTANT_PREFIX = "assistant:"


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
            app.state.gateway = Gateway(client)
            yield

    app = FastAPI(title="Hisar agent-service", lifespan=lifespan)
    errors.install(app)

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    @app.post("/v1/chat/completions")
    async def chat_completions(request: Request, caller: CallerKey = Depends(_caller)):
        body = await request.json()
        model = str(body.get("model", ""))
        if model.startswith(ASSISTANT_PREFIX):
            # Asistan tablosu ve ajan döngüsü 1.5'te; o zamana kadar hiçbir asistan yok.
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")

        gateway = request.app.state.gateway.scoped(caller)
        if body.get("stream"):
            return StreamingResponse(await gateway.open_stream(body), media_type="text/event-stream")
        return await gateway.chat(body)

    return app


async def _caller(request: Request) -> CallerKey:
    scheme, _, key = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not key.strip():
        raise AppError("missing_api_key", 401, "Authorization: Bearer <anahtar> gerekli")
    return await request.app.state.gateway.verify(key.strip())


app = create_app()
