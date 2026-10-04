"""LiteLLMMcpClient: müşterinin anahtarıyla /mcp; SSE ayrıştırma, hata metni, çıktı sınırı (ADR-021)."""
import json
import uuid

import httpx
import pytest

from agent_service.adapters.litellm_mcp import OUTPUT_LIMIT, LiteLLMMcpClient
from agent_service.domain.caller import CallerKey
from hisar_core.errors import AppError

CALLER = CallerKey(key="sk-musteri", tenant_id=uuid.uuid4(), alias="a", team_id="t")


def _client(handler):
    return LiteLLMMcpClient(httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://litellm"))


def _sse(result, rid):
    return httpx.Response(200, text="event: message\ndata: " + json.dumps(
        {"jsonrpc": "2.0", "id": rid, "result": result}) + "\n\n")


async def test_list_and_call_with_caller_key():
    seen = []

    def handler(r):
        body = json.loads(r.content)
        seen.append((r.url.path, r.headers["authorization"], body.get("method"), r.headers.get("mcp-session-id")))
        if body.get("method") == "initialize":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {}}, headers={"mcp-session-id": "s"})
        if body.get("method") == "tools/list":
            return _sse({"tools": [{"name": "hx_a-oku", "description": "d", "inputSchema": {"type": "object"}}]}, 2)
        if body.get("method") == "tools/call":
            return _sse({"content": [{"type": "text", "text": "x" * (OUTPUT_LIMIT + 50)}], "isError": False}, 3)
        return httpx.Response(202)

    c = _client(handler)
    specs = await c.list_tools(CALLER)
    assert [(s.name, s.input_schema) for s in specs] == [("hx_a-oku", {"type": "object"})]
    text, failed = await c.call(CALLER, "hx_a-oku", {"a": 1})
    assert not failed and len(text) == OUTPUT_LIMIT
    assert {auth for _, auth, _, _ in seen} == {"Bearer sk-musteri"} and {p for p, *_ in seen} == {"/mcp"}
    assert seen[-1][3] == "s"


async def test_tool_error_and_unreachable():
    def handler(r):
        body = json.loads(r.content)
        if body.get("method") == "initialize":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {}})
        if body.get("method") == "tools/call":
            return _sse({"content": [{"type": "text", "text": "not allowed"}], "isError": True}, 3)
        return httpx.Response(202)

    assert await _client(handler).call(CALLER, "x", {}) == ("not allowed", True)
    with pytest.raises(AppError) as e:
        await _client(lambda r: httpx.Response(500)).list_tools(CALLER)
    assert e.value.code == "mcp_unreachable"
