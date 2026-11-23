"""İstek gövdesi üst sınırı (saf ASGI). Traefik'in `buffering` ara katmanı yanıtı da tamponladığından
akışlı (SSE) yollarda kullanılamaz (ölçüldü 2026-10-04: 128 parça tek seferde geldi); bu yollarda sınır
uygulamada. Content-Length varsa gövde okunmadan, yoksa okunurken sayılarak reddedilir (413).
"""
from __future__ import annotations

import json
from collections.abc import Callable

from starlette.types import ASGIApp, Message, Receive, Scope, Send

_TOO_LARGE = json.dumps({"error": {"code": "payload_too_large", "message": "İstek gövdesi çok büyük",
                                   "request_id": ""}}).encode()


class BodyLimitMiddleware:
    def __init__(self, app: ASGIApp, max_bytes: int, applies: Callable[[str], bool] = lambda _path: True) -> None:
        self.app, self.max_bytes, self.applies = app, max_bytes, applies

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self.applies(scope.get("path", "")):
            await self.app(scope, receive, send)
            return
        headers: dict[bytes, bytes] = dict(scope.get("headers") or [])
        length = headers.get(b"content-length")
        if length is not None and (not length.isdigit() or int(length) > self.max_bytes):
            await _reject(send)
            return
        seen = 0

        async def limited_receive() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > self.max_bytes:
                    raise _TooLargeError
            return message

        try:
            await self.app(scope, limited_receive, send)
        except _TooLargeError:
            await _reject(send)


class _TooLargeError(Exception):
    pass


async def _reject(send: Send) -> None:
    await send({"type": "http.response.start", "status": 413,
                "headers": [(b"content-type", b"application/json"),
                            (b"content-length", str(len(_TOO_LARGE)).encode())]})
    await send({"type": "http.response.body", "body": _TOO_LARGE})
