"""ApiBridge'in httpx uygulaması (ADR-051): portal-api → api-bridge (iç ağ, servis belirteci)."""
from __future__ import annotations

from typing import Any
from uuid import UUID

import httpx

from hisar_core.errors import AppError, relay
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.connections.domain.api_tools import bridge_token
from modules.connections.ports import ApiCheck

# api-bridge'in aktarılan kodları (ADR-095 aktarım kuralı); gerisi api_bridge_unavailable 502
BRIDGE_ERRORS = {"not_found": 404, "validation_error": 422, "api_call_invalid": 422, "api_spec_fetch_failed": 422,
                 "api_spec_invalid": 422, "mcp_destructive_tool_blocked": 422,
                 "mcp_not_approved": 409}

class HttpApiBridge:
    def __init__(self, client: httpx.AsyncClient, base_url: str, secret: str, service_token: str, *,
                 timeout_s: float) -> None:
        """`secret`: bağlantı belirteçlerinin türetme anahtarı (LiteLLM'e verilir); `service_token`: portal → köprü
        çağrılarının kendi belirteci (SG F1.4)."""
        self._client, self._base, self._secret = client, base_url.rstrip("/"), secret
        self._service_token, self._timeout = service_token, timeout_s

    def connection_url(self, tenant_id: UUID, connection_id: UUID) -> str:
        return f"{self._base}/t/{tenant_id}/c/{connection_id}/mcp"

    def connection_token(self, tenant_id: UUID, connection_id: UUID) -> str:
        return bridge_token(self._secret, tenant_id, connection_id)

    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            r = await self._client.post(f"{self._base}{path}", json=body, timeout=self._timeout,
                                        headers={SERVICE_TOKEN_HEADER: self._service_token})
        except httpx.HTTPError:
            raise AppError("api_bridge_unavailable", 502, "API köprüsüne ulaşılamadı") from None
        if r.is_error:
            raise relay(r.status_code, _json(r), "api_bridge_unavailable", BRIDGE_ERRORS)
        return r.json()

    async def fetch_spec(self, url: str) -> str:
        return str((await self._post("/spec/fetch", {"url": url}))["text"])

    async def try_operation(self, tenant_id: UUID, connection_id: UUID, name: str, arguments: dict[str, Any]
                            ) -> tuple[str, bool]:
        out = await self._post(f"/t/{tenant_id}/c/{connection_id}/try", {"name": name, "arguments": arguments})
        return str(out["text"]), bool(out["is_error"])

    async def check(self, tenant_id: UUID, connection_id: UUID) -> ApiCheck:
        out = await self._post(f"/t/{tenant_id}/c/{connection_id}/check", {})
        return ApiCheck({str(k): str(v) for k, v in out["skipped"].items()}, int(out["unfinished"]))


def _json(r: httpx.Response) -> object:
    try:
        return r.json()
    except ValueError:
        return None
