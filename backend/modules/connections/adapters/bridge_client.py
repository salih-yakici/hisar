"""ApiBridge'in httpx uygulaması (ADR-051): portal-api → api-bridge (iç ağ, servis belirteci)."""
from __future__ import annotations

from uuid import UUID

import httpx

from hisar_core.errors import AppError
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.connections.domain.api_tools import bridge_token


class HttpApiBridge:
    def __init__(self, client: httpx.AsyncClient, base_url: str, secret: str, service_token: str) -> None:
        """`secret`: bağlantı belirteçlerinin türetme anahtarı (LiteLLM'e verilir); `service_token`: portal → köprü
        çağrılarının kendi belirteci (SG F1.4)."""
        self._client, self._base, self._secret = client, base_url.rstrip("/"), secret
        self._service_token = service_token

    def connection_url(self, tenant_id: UUID, connection_id: UUID) -> str:
        return f"{self._base}/t/{tenant_id}/c/{connection_id}/mcp"

    def connection_token(self, tenant_id: UUID, connection_id: UUID) -> str:
        return bridge_token(self._secret, tenant_id, connection_id)

    async def _post(self, path: str, body: dict) -> dict:
        try:
            r = await self._client.post(f"{self._base}{path}", json=body, timeout=30.0,
                                        headers={SERVICE_TOKEN_HEADER: self._service_token})
        except httpx.HTTPError:
            raise AppError("api_bridge_unavailable", 502, "API köprüsüne ulaşılamadı") from None
        if r.status_code >= 400:  # noqa: PLR2004 DZ2 taban (ADR-094)
            try:
                err = r.json().get("error") or {}
            except ValueError:
                err = {}
            raise AppError(err.get("code") or "api_bridge_unavailable", r.status_code if r.status_code < 500 else 502,  # noqa: PLR2004 DZ2 taban (ADR-094)
                           err.get("message") or "API köprüsü hata döndü")
        return r.json()

    async def fetch_spec(self, url: str) -> str:
        return str((await self._post("/spec/fetch", {"url": url}))["text"])

    async def try_operation(self, tenant_id: UUID, connection_id: UUID, name: str, arguments: dict
                            ) -> tuple[str, bool]:
        out = await self._post(f"/t/{tenant_id}/c/{connection_id}/try", {"name": name, "arguments": arguments})
        return str(out["text"]), bool(out["is_error"])
