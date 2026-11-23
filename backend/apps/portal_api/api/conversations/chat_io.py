"""Portal sohbet yanıtı: tek seferlik (ChatOut) ve akış (SSE): `data: {"type": ...}` olayları — delta, step,
done (ChatOut), error.

İlk olay yanıt başlamadan beklenir: doğrulama, sınır ve agent-service'in açılış hataları normal HTTP
hata yanıtı olur; akış başladıktan sonraki hata `error` olayıdır.
"""
from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator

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
)

log = logging.getLogger("hisar.chat")


def chat_out(result) -> ChatOut:
    """Cevabın alanları adlarıyla (S10); yalnızca adımlar `step_out` ile (alt adımlar `children` → `steps`)."""
    return ChatOut.of(result, steps=[step_out(s) for s in result.steps])


def pending_out(p) -> ChatPendingActionOut | None:
    return None if p is None else ChatPendingActionOut.model_validate(p)


def step_out(s: ChatStep) -> ChatStepOut:
    return ChatStepOut.of(s, steps=[step_out(c) for c in s.children])


_HEADERS = {"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"}


def _encode(event: ChatEvent) -> bytes:
    if isinstance(event, ChatDelta):
        payload = {"type": "delta", "text": event.text}
    elif isinstance(event, ChatProgress):
        payload = {"type": "step", **step_out(event.step).model_dump(mode="json", exclude_none=True)}
    elif isinstance(event, ChatQueued):
        payload = {"type": "queued", "position": event.position}
    elif isinstance(event, ChatStatus):
        payload = {"type": "status", "text": event.text}
    elif isinstance(event, ChatAnswer):
        payload = {"type": "done", **chat_out(event).model_dump(mode="json")}
    else:  # pragma: no cover
        raise TypeError(event)
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()


async def sse_response(events: AsyncIterator[ChatEvent]) -> StreamingResponse:
    first = await anext(events)

    async def body() -> AsyncIterator[bytes]:
        yield _encode(first)
        try:
            async for event in events:
                yield _encode(event)
        except AppError as exc:
            error: dict[str, object] = {"type": "error", "code": exc.code, "message": exc.message}
            if exc.details:
                error["details"] = exc.details
            yield f"data: {json.dumps(error, ensure_ascii=False)}\n\n".encode()
        except Exception:
            log.exception("chat.stream_failed")
            yield b'data: {"type": "error", "code": "internal_error", "message": "Beklenmeyen hata"}\n\n'

    return StreamingResponse(body(), media_type="text/event-stream", headers=_HEADERS)
