"""McpGateway'in LiteLLM uygulaması (ADR-021), master key yalnızca portal-api'de.

Araç keşfi MCP protokol ucundan (`/<sunucu>/mcp`): REST listesi readOnlyHint'i düşürüyor (ölçüldü, LiteLLM 1.103).
Oturum ve taşıma `langchain-mcp-adapters`'ın (`create_session`, resmî `mcp` SDK'sı; H20 adım 6). LiteLLM'in sunucuya
giden bağlantısı mcp-egress vekilinden geçer.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
from langchain_mcp_adapters.sessions import StreamableHttpConnection, create_session

from hisar_core.errors import AppError
from modules.connections.contract import McpTool

_UNAVAILABLE = ("gateway_unavailable", 502, "Model geçidine ulaşılamıyor")
_UNREACHABLE = ("mcp_unreachable", 502, "MCP sunucusuna ulaşılamadı ya da araçları okunamadı")
_AUTH_FAILED = ("mcp_auth_failed", 502,
                "Bağlı sistem kimlik bilgisini reddetti; kullanıcı adı / anahtarı kontrol edip güncelle")
_AUTH = {"none": "none", "bearer": "bearer_token", "api_key": "api_key", "basic": "basic"}


class LiteLLMMcp:
    def __init__(self, client: httpx.AsyncClient, *, base_url: str, master_key: str,
                 mcp_client_factory: Any = None) -> None:
        """`mcp_client_factory`: MCP oturumunun httpx istemcisini kuran işlev (testte sahte taşıma)."""
        self._client, self._base, self._factory = client, base_url, mcp_client_factory
        self._headers = {"Authorization": f"Bearer {master_key}"}

    async def create_server(self, server_name: str, url: str, auth: str, secret: str | None,
                            description: str) -> str:
        body: dict = {"server_name": server_name, "alias": server_name, "description": description[:200],
                      "transport": "http", "url": url, "auth_type": _AUTH[auth],
                      "allow_all_keys": False, "timeout": 30}          # hiçbir anahtara açık değil
        if auth != "none":
            body["credentials"] = {"auth_value": secret or ""}
        r = await self._call("POST", "/v1/mcp/server", json=body)
        if r.status_code not in (200, 201):
            raise AppError(*_UNAVAILABLE)
        return str(r.json()["server_id"])

    async def update_credentials(self, server_id: str, server_name: str, url: str, auth: str, secret: str | None,
                                 description: str) -> None:
        """Kimlik bilgisini değiştir (bağlantı silinmeden). Sunucu yine hiçbir anahtara açık değil."""
        body: dict = {"server_id": server_id, "server_name": server_name, "alias": server_name,
                      "description": description[:200], "transport": "http", "url": url, "auth_type": _AUTH[auth],
                      "allow_all_keys": False, "timeout": 30}
        if auth != "none":
            body["credentials"] = {"auth_value": secret or ""}
        r = await self._call("PUT", "/v1/mcp/server", json=body)
        if r.status_code not in (200, 201, 202):                    # LiteLLM güncellemede 202 döner (ölçüldü)
            raise AppError(*_UNAVAILABLE)

    async def delete_server(self, server_id: str) -> None:
        r = await self._call("DELETE", f"/v1/mcp/server/{server_id}")
        if r.status_code not in (200, 202, 204, 404):
            raise AppError(*_UNAVAILABLE)

    async def list_tools(self, server_name: str) -> list[McpTool]:
        connection: StreamableHttpConnection = {
            "transport": "streamable_http", "url": f"{self._base}/{server_name}/mcp", "headers": dict(self._headers),
            "timeout": 40}
        if self._factory is not None:
            connection["httpx_client_factory"] = self._factory
        try:
            async with create_session(connection) as session:
                await session.initialize()
                listed = await session.list_tools()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 — taşıma, oturum, protokol hatası: sunucuya ulaşılamadı
            raise AppError(*_UNREACHABLE) from exc
        prefix = f"{server_name}-"
        # LiteLLM sunucu hatasını boş araç listesiyle bildirir (_meta.server_outcomes): 401 ayrı ve anlaşılır hata
        outcome = ((listed.meta or {}).get("litellm.ai/server_outcomes") or {}).get(server_name) or {}
        if outcome.get("status") == "auth_required" or outcome.get("http_status") in (401, 403):
            raise AppError(*_AUTH_FAILED)
        if outcome.get("status") not in (None, "ok", "success") and not listed.tools:
            raise AppError(*_UNREACHABLE)
        tools = []
        for t in listed.tools:
            annotations = t.annotations
            raw = t.model_dump(by_alias=True, exclude_none=True)
            tools.append(McpTool(name=t.name.removeprefix(prefix),
                                 title=(annotations.title if annotations else None) or t.title,
                                 description=str(t.description or "")[:500],
                                 read_only=bool(annotations and annotations.readOnlyHint is True),
                                 destructive=bool(annotations and annotations.destructiveHint is True),
                                 schema_tokens=_tokens(raw),
                                 input_schema=t.inputSchema if isinstance(t.inputSchema, dict) else {"type": "object"}))
        return tools

    async def set_team_permissions(self, team_id: str, permissions: dict[str, list[str]]) -> None:
        r = await self._call("POST", "/team/update", json={"team_id": team_id, "object_permission": {
            "mcp_servers": list(permissions), "mcp_tool_permissions": permissions}})
        if r.status_code != 200:
            raise AppError(*_UNAVAILABLE)

    async def _call(self, method: str, path: str, **kwargs) -> httpx.Response:
        kwargs.setdefault("headers", self._headers)
        try:
            return await self._client.request(method, f"{self._base}{path}", timeout=40, **kwargs)
        except httpx.HTTPError:
            raise AppError(*_UNREACHABLE) from None


def _tokens(tool: dict) -> int:
    """Asistanın her istekte modele gönderdiği araç tanımının yaklaşık boyutu (3 karakter ≈ 1 token)."""
    text = json.dumps(tool.get("inputSchema") or {}, ensure_ascii=False) + str(tool.get("description") or "")
    return len(text) // 3 + 20
