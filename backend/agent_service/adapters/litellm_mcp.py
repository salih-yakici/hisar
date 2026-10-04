"""McpTools'un LiteLLM uygulaması: MCP protokol ucu (/mcp), müşterinin anahtarıyla (ADR-009, ADR-021).

LiteLLM takım izni (object_permission) yalnızca kurumun açtığı salt okunur araçları listeler ve çağırtır;
sunucuya giden bağlantı mcp-egress vekilinden geçer. Bu adaptörde master key yoktur.
"""
from __future__ import annotations

import httpx

from agent_service.domain.caller import CallerKey
from agent_service.ports import McpToolSpec
from hisar_core.errors import AppError
from hisar_core.mcp_rpc import initialize_message, rpc_result

_UNREACHABLE = ("mcp_unreachable", 502, "Bağlı sisteme ulaşılamadı")
OUTPUT_LIMIT = 8000


class LiteLLMMcpClient:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def _session(self, caller: CallerKey) -> dict:
        headers = {"Authorization": f"Bearer {caller.key}", "Accept": "application/json, text/event-stream"}
        r = await self._post(headers, initialize_message("hisar-agent"))
        if r.status_code != 200:
            raise AppError(*_UNREACHABLE)
        if r.headers.get("mcp-session-id"):
            headers["mcp-session-id"] = r.headers["mcp-session-id"]
        await self._post(headers, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        return headers

    async def list_tools(self, caller: CallerKey) -> list[McpToolSpec]:
        headers = await self._session(caller)
        r = await self._post(headers, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        try:
            tools = rpc_result(r.text).get("tools") or []
        except ValueError:
            raise AppError(*_UNREACHABLE) from None
        return [McpToolSpec(str(t.get("name")), str(t.get("description") or "")[:500],
                            t.get("inputSchema") if isinstance(t.get("inputSchema"), dict) else {"type": "object"})
                for t in tools if t.get("name")]

    async def call(self, caller: CallerKey, name: str, arguments: dict) -> tuple[str, bool]:
        headers = await self._session(caller)
        r = await self._post(headers, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                       "params": {"name": name, "arguments": arguments}})
        try:
            result = rpc_result(r.text)
        except ValueError:
            raise AppError(*_UNREACHABLE) from None
        text = "\n".join(str(c.get("text", "")) for c in result.get("content") or [] if c.get("type") == "text")
        return text[:OUTPUT_LIMIT], bool(result.get("isError"))

    async def _post(self, headers: dict, body: dict) -> httpx.Response:
        try:
            return await self._client.post("/mcp", headers=headers, json=body, timeout=40)
        except httpx.HTTPError:
            raise AppError(*_UNREACHABLE) from None
