"""Servisler arası belirteç denetimi (kimlik ilkesi, B6; HS): iç uçlar yalnızca belirteci taşıyan servisi kabul eder.

Her çağıran-çağrılan çiftinin kendi belirteci var (SG F1.4): çağrılan, çağıran adı → belirteç eşlemini tutar; bir
çağıranın belirteci sızarsa yalnızca o çift yenilenir ve kimin çağırdığı bilinir (`request.state.service_caller`).
Tanımsız belirteç hiçbir çağrıyı geçirmez; karşılaştırma sabit sürede (`hmac.compare_digest`), her girdi denenir.
"""
from __future__ import annotations

import hmac
from collections.abc import Awaitable, Callable, Mapping

from fastapi import Request

from hisar_core.errors import AppError

SERVICE_TOKEN_HEADER = "x-hisar-service-token"


def match_service_token(given: str, tokens: Mapping[str, str | None]) -> str | None:
    """Belirteci taşıyan çağıranın adı; eşleşme yoksa None. Erken çıkmaz (eşleşen girdinin sırası sızmaz)."""
    caller = None
    for name, token in tokens.items():
        if token and hmac.compare_digest(given.encode(), token.encode()) and caller is None:
            caller = name
    return caller


def require_service_token(tokens: Callable[[], Mapping[str, str | None]]
                          ) -> Callable[[Request], Awaitable[None]]:
    """FastAPI bağımlılığı üretir; `tokens` her çağrıda okunur (ayar testlerde değişebilir)."""
    async def require_service(request: Request) -> None:
        caller = match_service_token(request.headers.get(SERVICE_TOKEN_HEADER, ""), tokens())
        if caller is None:
            raise AppError("not_authenticated", 401, "Servis belirteci geçersiz")
        request.state.service_caller = caller
    return require_service
