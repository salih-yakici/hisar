"""`GuardStatus`'un HTTP uygulaması (B3): portal-api ve ops-api → guard-service `GET /internal/status`. Servise
ulaşılamazsa ya da yanıt okunamazsa `UNREACHABLE` (uyarı gösterilir; hata yükseltmez, K3)."""
from __future__ import annotations

from modules.guard.adapters.http_transport import HttpGuardTransport
from modules.guard.contract import UNREACHABLE, GuardServiceUnavailableError, ServiceStatus
from modules.guard.domain.wire import status_from_json


class HttpGuardStatus:
    def __init__(self, transport: HttpGuardTransport) -> None:
        self._t = transport

    async def status(self) -> ServiceStatus:
        try:
            return status_from_json(await self._t.request("GET", "/internal/status"))
        except (GuardServiceUnavailableError, ValueError):
            return UNREACHABLE
