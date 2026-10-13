"""Servisler arası belirteç denetimi (kimlik ilkesi, B6; HS): iç uçlar yalnızca belirteci taşıyan servisi kabul eder.

Belirteç tanımsızsa hiçbir çağrı geçmez; karşılaştırma sabit sürede (`hmac.compare_digest`).
"""
from __future__ import annotations

import hmac
from collections.abc import Awaitable, Callable

from fastapi import Request

from hisar_core.errors import AppError

SERVICE_TOKEN_HEADER = "x-hisar-service-token"


def require_service_token(expected: Callable[[], str | None]) -> Callable[[Request], Awaitable[None]]:
    """FastAPI bağımlılığı üretir; `expected` her çağrıda okunur (ayar testlerde değişebilir)."""
    async def require_service(request: Request) -> None:
        token = expected()
        given = request.headers.get(SERVICE_TOKEN_HEADER, "")
        if not token or not hmac.compare_digest(given.encode(), token.encode()):
            raise AppError("not_authenticated", 401, "Servis belirteci geçersiz")
    return require_service
