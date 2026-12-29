"""Portal sohbet yanıtı: tek seferlik (ChatOut) ve akış (SSE): `data: {"type": ...}` olayları — delta, step,
done (ChatOut), error.

İlk olay yanıt başlamadan beklenir: doğrulama, sınır ve agent-service'in açılış hataları normal HTTP
hata yanıtı olur; akış başladıktan sonraki hata `error` olayıdır. Olay gelmeden `SILENCE_S` geçerse yanıt başlar ve
veri gelene kadar aynı aralıkla yorum satırı gider (`paced`, CAK): aradaki vekil sessiz bağlantıyı kesmesin.
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing

from fastapi.responses import StreamingResponse

from apps.portal_api.api.conversations.schemas import (
    ChatOut,
    ChatPendingActionOut,
    ChatStepOut,
)
from hisar_core.errors import AppError
from modules.conversations.contract import (
    ChatAnswer,
    ChatDelta,
    ChatEvent,
    ChatProgress,
    ChatQueued,
    ChatStatus,
    ChatStep,
    PendingActionInfo,
)

log = logging.getLogger("hisar.chat")


def chat_out(result: ChatAnswer) -> ChatOut:
    """Cevabın alanları adlarıyla (S10); yalnızca adımlar `step_out` ile (alt adımlar `children` → `steps`)."""
    return ChatOut.of(result, steps=[step_out(s) for s in result.steps])


def pending_out(p: PendingActionInfo | None) -> ChatPendingActionOut | None:
    return None if p is None else ChatPendingActionOut.model_validate(p)


def step_out(s: ChatStep) -> ChatStepOut:
    return ChatStepOut.of(s, steps=[step_out(c) for c in s.children])


SILENCE_S = 15
SILENCE = b": bekliyor\n\n"          # sabit SSE yorumu: olay değil, istemci atlar
_HEADERS = {"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"}


def _encode(event: ChatEvent) -> bytes:
    if isinstance(event, ChatDelta):
        payload = {"type": "delta", "text": event.text}
    elif isinstance(event, ChatProgress):
        payload = {"type": "step", **step_out(event.step).model_dump(mode="json", exclude_none=True)}
    elif isinstance(event, ChatQueued):
        payload = {"type": "queued", "position": event.position}
        if event.reason is not None:            # asistan sırasında alan yok (biçim değişmez)
            payload["reason"] = event.reason
    elif isinstance(event, ChatStatus):
        payload = {"type": "status", "text": event.text}
    else:
        payload = {"type": "done", **chat_out(event).model_dump(mode="json")}
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()


async def paced(events: AsyncIterator[ChatEvent]) -> AsyncIterator[ChatEvent | None]:
    """Olaylar; `SILENCE_S` boyunca olay yoksa None (çağıran `SILENCE` yazar). İlk olay burada beklenir: ondan önceki
    hata çağırana yükselir ve normal HTTP yanıtı olur."""
    beats = _beats(events)
    first = await anext(beats)

    async def rest() -> AsyncIterator[ChatEvent | None]:
        async with aclosing(beats):
            yield first
            async for event in beats:
                yield event
    return rest()


async def _beats(events: AsyncIterator[ChatEvent]) -> AsyncGenerator[ChatEvent | None]:
    pending: asyncio.Future[ChatEvent] | None = None
    try:
        while True:
            pending = pending or asyncio.ensure_future(anext(events))
            done, _ = await asyncio.wait({pending}, timeout=SILENCE_S)
            if not done:
                yield None
                continue
            ready, pending = pending, None
            try:
                event = ready.result()
            except StopAsyncIteration:
                return
            yield event
    finally:
        if pending is not None:             # istemci koptu: süren çağrı da iptal edilir
            pending.cancel()


async def sse_response(events: AsyncIterator[ChatEvent]) -> StreamingResponse:
    beats = await paced(events)

    async def body() -> AsyncIterator[bytes]:
        try:
            async for event in beats:
                yield SILENCE if event is None else _encode(event)
        except AppError as exc:
            error: dict[str, object] = {"type": "error", "code": exc.code, "message": exc.message}
            if exc.details:
                error["details"] = exc.details
            yield f"data: {json.dumps(error, ensure_ascii=False)}\n\n".encode()
        except Exception:
            log.exception("chat.stream_failed")
            yield b'data: {"type": "error", "code": "internal_error", "message": "Beklenmeyen hata"}\n\n'

    return StreamingResponse(body(), media_type="text/event-stream", headers=_HEADERS)
