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
    ChatActionOut,
    ChatFileOut,
    ChatNotFoundOut,
    ChatOut,
    ChatPendingActionOut,
    ChatSourceOut,
    ChatStepOut,
    ChatUsageOut,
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
    return ChatOut(
        answer=result.answer,
        sources=[ChatSourceOut(n=s.n, document_id=s.document_id, filename=s.filename,
                               heading_path=list(s.heading_path), page_from=s.page_from) for s in result.sources],
        steps=[step_out(s) for s in result.steps],
        usage=ChatUsageOut(prompt_tokens=result.usage.prompt_tokens,
                           completion_tokens=result.usage.completion_tokens) if result.usage else None,
        duration_ms=result.duration_ms,
        not_found=ChatNotFoundOut(reason=result.not_found.reason, collections=list(result.not_found.collections))
        if getattr(result, "not_found", None) else None,
        conversation_id=getattr(result, "conversation_id", None),
        message_seq=getattr(result, "message_seq", None),
        pending_action=pending_out(getattr(result, "pending_action", None)),
        action=ChatActionOut(id=a.id, status=a.status) if (a := getattr(result, "action", None)) else None,  # type: ignore[arg-type]
        files=[ChatFileOut(id=f.id, name=f.name, size=f.size, content_type=f.content_type)
               for f in getattr(result, "files", ())],
    )


def pending_out(p) -> ChatPendingActionOut | None:
    if p is None:
        return None
    return ChatPendingActionOut(id=p.id, connection=p.connection, tool=p.tool, arguments=p.arguments,
                                expires_at=p.expires_at, via=list(getattr(p, "via", ())),
                                catalog=getattr(p, "catalog", None), title=getattr(p, "title", None),
                                four_eyes=bool(getattr(p, "four_eyes", False)))


def step_out(s: ChatStep) -> ChatStepOut:
    return ChatStepOut(tool=s.tool, arguments=s.arguments, ok=s.ok, error=s.error, pending=s.pending,
                       message=s.message, count=s.count, empty=s.empty, dry_run=s.dry_run, output=s.output,
                       steps=[step_out(c) for c in s.children], link=s.link, duration_ms=s.duration_ms,
                       catalog=s.catalog, title=s.title)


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
            event = {"type": "error", "code": exc.code, "message": exc.message}
            if exc.details:
                event["details"] = exc.details
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode()
        except Exception:
            log.exception("chat.stream_failed")
            yield b'data: {"type": "error", "code": "internal_error", "message": "Beklenmeyen hata"}\n\n'

    return StreamingResponse(body(), media_type="text/event-stream", headers=_HEADERS)
