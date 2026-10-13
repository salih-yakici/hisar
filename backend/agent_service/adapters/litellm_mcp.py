"""McpTools'un LiteLLM uygulaması: MCP protokol ucu (/mcp), müşterinin anahtarıyla (ADR-009, ADR-021).

LiteLLM takım izni (object_permission) yalnızca kurumun açtığı salt okunur araçları listeler ve çağırtır;
sunucuya giden bağlantı mcp-egress vekilinden geçer. Bu adaptörde master key yoktur.
"""
from __future__ import annotations

import httpx

from agent_service.domain.caller import CallerKey
from hisar_core.errors import AppError
from hisar_core.mcp_rpc import initialize_message, rpc_result
from modules.connections.contract import TOOL_OUTPUT_LIMIT

_UNREACHABLE = ("mcp_unreachable", 502, "Bağlı sisteme ulaşılamadı")
OUTPUT_LIMIT = TOOL_OUTPUT_LIMIT              # connections sözleşmesi (HS)


class LiteLLMMcpClient:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def _session(self, caller: CallerKey, path: str) -> dict:
        headers = {"Authorization": f"Bearer {caller.key}", "Accept": "application/json, text/event-stream"}
        r = await self._post(path, headers, initialize_message("hisar-agent"))
        if r.status_code != 200:
            raise AppError(*_UNREACHABLE)
        if r.headers.get("mcp-session-id"):
            headers["mcp-session-id"] = r.headers["mcp-session-id"]
        await self._post(path, headers, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        return headers

    async def call(self, caller: CallerKey, name: str, arguments: dict) -> tuple[str, bool]:
        """`name`: `<sunucu>-<araç>`. Çağrı o sunucunun ucundan (`/<sunucu>/mcp`, ADR-048): bir bağlantının sorunu
        diğerlerini etkilemez; takım izni yine LiteLLM'de denetlenir."""
        path = f"/{name.split('-', 1)[0]}/mcp"
        headers = await self._session(caller, path)
        r = await self._post(path, headers, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                             "params": {"name": name, "arguments": arguments}})
        try:
            result = rpc_result(r.text)
        except ValueError:
            raise AppError(*_UNREACHABLE) from None
        text = "\n".join(str(c.get("text", "")) for c in result.get("content") or [] if c.get("type") == "text")
        return text[:OUTPUT_LIMIT], bool(result.get("isError"))

    async def _post(self, path: str, headers: dict, body: dict) -> httpx.Response:
        try:
            return await self._client.post(path, headers=headers, json=body, timeout=40)
        except httpx.HTTPError:
            raise AppError(*_UNREACHABLE) from None
