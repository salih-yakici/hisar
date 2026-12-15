"""voice-agent uygulaması: `GET /health`, `WS /voice-agent/ws?t=<bilet>` (Traefik portal ana makinesinde bu yolu
buraya verir) ve `WS /voice-agent/sip?number=<dahili>` (TEL, ADR-106: yalnızca `sip` iç ağında Asterisk'ten; Traefik'te
yok). Bilet yoksa / geçersizse bağlantı 4401, kurum sınırı doluysa 4429, süreç doluysa 4503 ile kapanır. Telefon
yolunda Basic kimlik ve numara biçimi `accept()`'ten önce denetlenir (red: el sıkışma kurulmaz, T6); bilet kabulden
sonra istenir (Asterisk reddedilen el sıkışmayı yeniden dener, karşılanmayan numara için ikinci bilet istenmesin).
İçerik, bilet, anahtar ve numara loglanmaz."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

import httpx
import redis.asyncio as aioredis
from fastapi import FastAPI, WebSocket
from loguru import logger

from agent.asterisk import sip_authorized, valid_number
from agent.clients import HisarError
from agent.config import SETTINGS
from agent.session import Ticket, TicketError, acquire_slot, phone_ticket, release_slot, run_call, take_ticket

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
    await serve_call(websocket, ticket)


@app.websocket("/voice-agent/sip")
async def phone_call(websocket: WebSocket) -> None:
    number = websocket.query_params.get("number", "")
    if not sip_authorized(websocket.headers.get("authorization"), SETTINGS.telephony_user,
                          SETTINGS.telephony_password) or not valid_number(number):
        await websocket.close(code=1008)            # kabulden önce: el sıkışma 403 ile reddedilir
        return
    await websocket.accept()
    if _sessions.locked():                          # bilet (anahtar) basılmadan
        await websocket.close(code=4503)
        return
    try:
        ticket = await phone_ticket(websocket.app.state.http, SETTINGS, number)
    except HisarError as exc:
        logger.info(f"voice.phone_refused code={exc.code}")
        await websocket.close(code=4429 if exc.status == 429 else 4401)
        return
    except (TicketError, httpx.HTTPError) as exc:
        logger.warning(f"voice.phone_ticket_failed {type(exc).__name__}")
        await websocket.close(code=4401)
        return
    await serve_call(websocket, ticket)


async def serve_call(websocket: WebSocket, ticket: Ticket) -> None:
    """Süreç sınırı (semafor) ve kurumun eşzamanlı görüşme sınırı (tarayıcı ve telefon ortak), sonra görüşme."""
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
