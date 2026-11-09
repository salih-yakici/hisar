"""voice-agent uygulaması: `GET /health`, `WS /voice-agent/ws?t=<bilet>` (Traefik portal ana makinesinde bu yolu
buraya verir). Bilet yoksa / geçersizse bağlantı 4401, kurum sınırı doluysa 4429, süreç doluysa 4503 ile kapanır.
İçerik ve bilet loglanmaz."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

import httpx
import redis.asyncio as aioredis
from fastapi import FastAPI, WebSocket
from loguru import logger

from agent.config import SETTINGS
from agent.session import TicketError, acquire_slot, release_slot, run_call, take_ticket

_sessions = asyncio.Semaphore(SETTINGS.max_sessions)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = aioredis.from_url(SETTINGS.redis_url)
    app.state.http = httpx.AsyncClient()
    try:
        yield
    finally:
        await app.state.http.aclose()
        await app.state.redis.aclose()


app = FastAPI(title="Hisar voice-agent", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.websocket("/voice-agent/ws")
async def call(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        ticket = await take_ticket(websocket.app.state.redis, websocket.query_params.get("t", ""))
    except TicketError:
        await websocket.close(code=4401)
        return
    if _sessions.locked():
        await websocket.close(code=4503)
        return
    async with _sessions:
        if not await acquire_slot(websocket.app.state.redis, ticket):
            await websocket.close(code=4429)
            return
        try:
            summary = await run_call(websocket, ticket, SETTINGS, websocket.app.state.http)
            logger.info(f"voice.call_ended reason={summary['end_reason']} turns={summary['turns']}")
        finally:
            await release_slot(websocket.app.state.redis, ticket)
