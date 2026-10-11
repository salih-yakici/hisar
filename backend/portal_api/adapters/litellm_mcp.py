"""McpGateway'in LiteLLM uygulaması (ADR-021), master key yalnızca portal-api'de.

Araç keşfi MCP protokol ucundan (`/<sunucu>/mcp`, JSON-RPC): REST listesi readOnlyHint'i düşürüyor
(ölçüldü, LiteLLM 1.103). LiteLLM'in sunucuya giden bağlantısı mcp-egress vekilinden geçer.
"""
from __future__ import annotations

import json

import httpx

from hisar_core.errors import AppError
from hisar_core.mcp_rpc import initialize_message
from hisar_core.mcp_rpc import rpc_result as parse_rpc
from portal_api.domain.mcp import McpTool

_UNAVAILABLE = ("gateway_unavailable", 502, "Model geçidine ulaşılamıyor")
_UNREACHABLE = ("mcp_unreachable", 502, "MCP sunucusuna ulaşılamadı ya da araçları okunamadı")
_AUTH_FAILED = ("mcp_auth_failed", 502,
                "Bağlı sistem kimlik bilgisini reddetti; kullanıcı adı / anahtarı kontrol edip güncelle")
_AUTH = {"none": "none", "bearer": "bearer_token", "api_key": "api_key", "basic": "basic"}


def rpc_result(response: httpx.Response) -> dict:
    try:
        return parse_rpc(response.text)
    except ValueError:
        raise AppError(*_UNREACHABLE) from None


class LiteLLMMcp:
    def __init__(self, client: httpx.AsyncClient, *, base_url: str, master_key: str) -> None:
        self._client, self._base = client, base_url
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
        endpoint = f"/{server_name}/mcp"
        headers = {**self._headers, "Accept": "application/json, text/event-stream"}
        init = await self._call("POST", endpoint, headers=headers, json=initialize_message())
        if init.status_code != 200:
            raise AppError(*_UNREACHABLE)
        session = init.headers.get("mcp-session-id")
        if session:
            headers["mcp-session-id"] = session
        initialized = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        await self._call("POST", endpoint, headers=headers, json=initialized)
        listing = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
        r = await self._call("POST", endpoint, headers=headers, json=listing)
        if r.status_code != 200:
            raise AppError(*_UNREACHABLE)
        prefix = f"{server_name}-"
        result = rpc_result(r)
        # LiteLLM sunucu hatasını boş araç listesiyle bildirir (_meta.server_outcomes): 401 ayrı ve anlaşılır hata
        outcome = ((result.get("_meta") or {}).get("litellm.ai/server_outcomes") or {}).get(server_name) or {}
        if outcome.get("status") == "auth_required" or outcome.get("http_status") in (401, 403):
            raise AppError(*_AUTH_FAILED)
        if outcome.get("status") not in (None, "ok", "success") and not result.get("tools"):
            raise AppError(*_UNREACHABLE)
        tools = []
        for t in result.get("tools") or []:
            name = str(t.get("name") or "")
            annotations = t.get("annotations") or {}
            tools.append(McpTool(name=name.removeprefix(prefix), title=annotations.get("title") or t.get("title"),
                                 description=str(t.get("description") or "")[:500],
                                 read_only=annotations.get("readOnlyHint") is True,
                                 destructive=annotations.get("destructiveHint") is True,
                                 schema_tokens=_tokens(t),
                                 input_schema=t.get("inputSchema") if isinstance(t.get("inputSchema"), dict)
                                 else {"type": "object"}))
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
