"""Tabloda saklanan küçük görselin yanıtı (asistan avatarı, kurum logosu): ETag, 304 ve `nosniff`."""
from __future__ import annotations

from typing import Any

from fastapi import Request, Response

WEBP: dict[int | str, dict[str, Any]] = {200: {"content": {"image/webp": {}}}}      # OpenAPI: yanıt gövdesi


def webp_response(request: Request, image: bytes, sha256: str, cache_control: str) -> Response:
    etag = f'"{sha256}"'
    headers = {"ETag": etag, "Cache-Control": cache_control, "X-Content-Type-Options": "nosniff"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(image, media_type="image/webp", headers=headers)
