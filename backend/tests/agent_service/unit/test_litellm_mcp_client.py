"""LiteLLMMcpClient (H20 adım 6, langchain-mcp-adapters oturumu): müşterinin anahtarıyla sunucu başına uç
(/<sunucu>/mcp, ADR-048); JSON ve SSE yanıt, oturum kimliği, hata metni, çıktı sınırı (ADR-021), ulaşılamama."""
import json
import uuid

import httpx
import pytest

from apps.agent_service.adapters.litellm_mcp import OUTPUT_LIMIT, LiteLLMMcpClient
from apps.agent_service.domain.caller import CallerKey
from hisar_core.errors import AppError

CALLER = CallerKey(key="sk-musteri", tenant_id=uuid.uuid4(), alias="a", team_id="t")
INIT = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "litellm",
                                                                                       "version": "1"}}


def _client(handler):
    def factory(headers=None, timeout=None, auth=None):
        return httpx.AsyncClient(transport=httpx.MockTransport(handler), headers=headers, timeout=timeout, auth=auth)
    return LiteLLMMcpClient("http://litellm", client_factory=factory)


def _server(call_result, seen, sse=True):
    """Streamable HTTP sunucusu: initialize (oturum kimliği), initialized (202), tools/call (SSE ya da JSON)."""
    def handler(r: httpx.Request) -> httpx.Response:
        if r.method != "POST":
            return httpx.Response(405 if r.method == "GET" else 200)
        body = json.loads(r.content)
        seen.append((r.url.path, r.headers.get("authorization"), body.get("method"), r.headers.get("mcp-session-id")))
        if body.get("method") == "initialize":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": INIT},
                                  headers={"mcp-session-id": "s1"})
        if "id" not in body:
            return httpx.Response(202)
        # SDK başarılı çağrıdan sonra çıktı şemasını doğrulamak için oturumda bir kez listeler (MCP spesifikasyonu)
        result = {"tools": [{"name": "hx_a-oku", "inputSchema": {"type": "object"}}]} \
            if body.get("method") == "tools/list" else call_result
        payload = {"jsonrpc": "2.0", "id": body["id"], "result": result}
        if sse:
            return httpx.Response(200, text=f"event: message\ndata: {json.dumps(payload)}\n\n",
                                  headers={"content-type": "text/event-stream"})
        return httpx.Response(200, json=payload)
    return handler


async def test_call_with_caller_key_on_server_endpoint_and_session():
    seen = []
    result = {"content": [{"type": "text", "text": "x" * (OUTPUT_LIMIT + 50)}], "isError": False}
    text, failed = await _client(_server(result, seen)).call(CALLER, "hx_a-oku", {"a": 1})
    assert not failed and len(text) == OUTPUT_LIMIT
    assert {auth for _, auth, _, _ in seen} == {"Bearer sk-musteri"} and {p for p, *_ in seen} == {"/hx_a/mcp"}
    assert [m for _, _, m, _ in seen] == ["initialize", "notifications/initialized", "tools/call", "tools/list"]
    assert seen[-1][3] == "s1"                                                    # oturum kimliği taşınır


async def test_json_response_tool_error_and_unreachable():
    seen = []
    result = {"content": [{"type": "text", "text": "not allowed"}], "isError": True}
    assert await _client(_server(result, seen, sse=False)).call(CALLER, "hx_a-yaz", {}) == ("not allowed", True)
    with pytest.raises(AppError) as e:
        await _client(lambda r: httpx.Response(500)).call(CALLER, "hx_a-oku", {})
    assert e.value.code == "mcp_unreachable"
