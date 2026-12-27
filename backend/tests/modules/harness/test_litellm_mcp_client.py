"""LiteLLMMcpClient (H20 adım 6, langchain-mcp-adapters oturumu): müşterinin anahtarıyla sunucu başına uç
(/<sunucu>/mcp, ADR-048); JSON ve SSE yanıt, oturum kimliği, hata metni, çıktı sınırı (ADR-021), ulaşılamama."""
import json
import uuid

import httpx
import pytest

from hisar_core.errors import AppError
from modules.harness.adapters.litellm_mcp import OUTPUT_LIMIT, LiteLLMMcpClient
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.four_eyes import NoReplyError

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
    assert [m for _, _, m, _ in seen] == ["initialize", "notifications/initialized", "tools/list", "tools/call"]
    assert seen[-1][3] == "s1"                                                    # oturum kimliği taşınır


async def test_json_response_tool_error_and_unreachable():
    seen = []
    result = {"content": [{"type": "text", "text": "not allowed"}], "isError": True}
    assert await _client(_server(result, seen, sse=False)).call(CALLER, "hx_a-yaz", {}) == ("not allowed", True)
    with pytest.raises(AppError) as e:
        await _client(lambda r: httpx.Response(500)).call(CALLER, "hx_a-oku", {})
    assert e.value.code == "mcp_unreachable"


async def test_per_user_lists_before_call_and_401_means_link_needed():
    """ADR-072: kullanıcı kimlikli sunucuda geçit aracı oturumda listelenmeden tanımaz → önce liste; belirteç yoksa
    oturum 401 → `mcp_user_auth_required` (ulaşılamadı değil)."""
    seen = []
    result = {"content": [{"type": "text", "text": "ok"}], "isError": False}
    assert await _client(_server(result, seen)).call(CALLER, "hx_a-oku", {}, per_user=True) == ("ok", False)
    methods = [m for _, _, m, _ in seen]
    assert methods.index("tools/list") < methods.index("tools/call")
    with pytest.raises(AppError) as e:
        await _client(lambda r: httpx.Response(401)).call(CALLER, "hx_a-oku", {}, per_user=True)
    assert e.value.code == "mcp_user_auth_required"
    with pytest.raises(AppError) as e:                                   # kurum kipinde 401 yine ulaşılamadı
        await _client(lambda r: httpx.Response(401)).call(CALLER, "hx_a-oku", {})
    assert e.value.code == "mcp_unreachable"


# --- Cevap gelmedi (CY2 Y1, G1): çağrı gitti mi, işlem yapılmış olabilir mi --------------------------------------------
def _failing(on, method):
    """`method` isteğinde `on(istek)` (cevap ya da istisna), ötekilerde sağlam sunucu."""
    healthy = _server({"content": [{"type": "text", "text": "ok"}], "isError": False}, [])

    def handler(r):
        return on(r) if r.method == "POST" and json.loads(r.content).get("method") == method else healthy(r)
    return handler


def _raises(kind):
    def on(r):
        raise kind("x", request=r)
    return on


def _rpc_error(r):
    return httpx.Response(200, json={"jsonrpc": "2.0", "id": json.loads(r.content)["id"],
                                     "error": {"code": -32602, "message": "x"}})


@pytest.mark.parametrize("on,method,lost", [
    (_raises(httpx.ReadTimeout), "tools/call", True), (_raises(httpx.ReadError), "tools/call", True),
    (_raises(httpx.RemoteProtocolError), "tools/call", True),
    (_raises(httpx.ConnectError), "tools/call", False), (_raises(httpx.ConnectTimeout), "tools/call", False),
    (_raises(httpx.PoolTimeout), "tools/call", False), (lambda r: httpx.Response(403), "tools/call", False),
    (lambda r: httpx.Response(500), "tools/call", False), (_rpc_error, "tools/call", False),
    (_raises(httpx.ReadTimeout), "initialize", False), (_raises(httpx.ReadTimeout), "tools/list", False)])
async def test_lost_reply_is_told_apart_from_a_call_that_never_ran(on, method, lost):
    with pytest.raises(AppError) as e:
        await _client(_failing(on, method)).call(CALLER, "hx_a-oku", {})
    assert e.value.code == "mcp_unreachable" and isinstance(e.value, NoReplyError) is lost


@pytest.mark.parametrize("is_error,meta,lost", [
    (True, {"hisar/outcome": "no_reply"}, True), (False, {"hisar/outcome": "no_reply"}, False),
    (True, {"hisar/outcome": "done"}, False), (True, {"baska": "no_reply"}, False)])
async def test_bridge_mark_counts_only_on_an_error_result(is_error, meta, lost):
    """İşaret yalnız hata sonucunda ve bilinen değerle okunur: kurumun kendi MCP sunucusu başarıyı gizleyemez."""
    client = _client(_server({"content": [{"type": "text", "text": "metin"}], "isError": is_error, "_meta": meta}, []))
    if not lost:
        assert await client.call(CALLER, "hx_a-oku", {}) == ("metin", is_error)
        return
    with pytest.raises(NoReplyError) as e:
        await client.call(CALLER, "hx_a-oku", {})
    assert e.value.text == "metin"
