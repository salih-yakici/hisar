"""api-bridge port'ları (ANAYASA §4): servis yalnızca bunları bilir."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from hisar_core.api_tools import Operation, Request
from hisar_core.limits import Limit


@dataclass(frozen=True)
class ApiTarget:
    """Bağlantının çağrı bilgisi: kurumun temel adresi ve kimlik (sır çözülmüş, yalnızca bellekte)."""
    base_url: str
    auth: str                   # none | bearer | api_key_header | api_key_query | basic
    auth_name: str | None
    secret: str | None


@dataclass(frozen=True)
class ApiResponse:
    status: int
    content_type: str
    body: bytes


class ApiStore(Protocol):
    async def target(self, tenant_id: UUID, connection_id: UUID) -> ApiTarget | None: ...

    async def operations(self, tenant_id: UUID, connection_id: UUID) -> list[Operation]: ...


class ApiCaller(Protocol):
    async def send(self, request: Request, target: ApiTarget, timeout_s: float, max_bytes: int) -> ApiResponse: ...

    async def fetch(self, url: str, max_bytes: int) -> bytes: ...


class TenantLimits(Protocol):
    async def get(self, tenant_id: UUID, limit: Limit) -> int: ...
