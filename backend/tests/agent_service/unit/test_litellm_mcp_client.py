"""LiteLLMMcpClient: müşterinin anahtarıyla sunucu başına uç (/<sunucu>/mcp, ADR-048); SSE ayrıştırma, hata metni,
çıktı sınırı (ADR-021)."""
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


async def test_call_with_caller_key_on_server_endpoint():
    seen = []

    def handler(r):
        body = json.loads(r.content)
        seen.append((r.url.path, r.headers["authorization"], body.get("method"), r.headers.get("mcp-session-id")))
        if body.get("method") == "initialize":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {}}, headers={"mcp-session-id": "s"})
        if body.get("method") == "tools/call":
            return _sse({"content": [{"type": "text", "text": "x" * (OUTPUT_LIMIT + 50)}], "isError": False}, 3)
        return httpx.Response(202)

    c = _client(handler)
    text, failed = await c.call(CALLER, "hx_a-oku", {"a": 1})
    assert not failed and len(text) == OUTPUT_LIMIT
    assert {auth for _, auth, _, _ in seen} == {"Bearer sk-musteri"} and {p for p, *_ in seen} == {"/hx_a/mcp"}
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
        await _client(lambda r: httpx.Response(500)).call(CALLER, "hx_a-oku", {})
    assert e.value.code == "mcp_unreachable"
