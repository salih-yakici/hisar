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

from hisar_core.errors import AppError
from portal_api.api.schemas import ChatOut, ChatSourceOut, ChatStepOut, ChatUsageOut
from portal_api.domain.chat import ChatAnswer, ChatDelta, ChatEvent, ChatProgress

log = logging.getLogger("hisar.chat")
def chat_out(result) -> ChatOut:
    return ChatOut(
        answer=result.answer,
        sources=[ChatSourceOut(n=s.n, document_id=s.document_id, filename=s.filename,
                               heading_path=list(s.heading_path), page_from=s.page_from) for s in result.sources],
        steps=[ChatStepOut(tool=s.tool, arguments=s.arguments, ok=s.ok) for s in result.steps],
        usage=ChatUsageOut(prompt_tokens=result.usage.prompt_tokens,
                           completion_tokens=result.usage.completion_tokens) if result.usage else None,
        duration_ms=result.duration_ms,
    )


_HEADERS = {"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"}


def _encode(event: ChatEvent) -> bytes:
    if isinstance(event, ChatDelta):
        payload = {"type": "delta", "text": event.text}
    elif isinstance(event, ChatProgress):
        payload = {"type": "step", "tool": event.step.tool, "ok": event.step.ok, "arguments": event.step.arguments}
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
            event = {"type": "error", "code": exc.code, "message": exc.message}
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode()
        except Exception:
            log.exception("chat.stream_failed")
            yield b'data: {"type": "error", "code": "internal_error", "message": "Beklenmeyen hata"}\n\n'

    return StreamingResponse(body(), media_type="text/event-stream", headers=_HEADERS)
