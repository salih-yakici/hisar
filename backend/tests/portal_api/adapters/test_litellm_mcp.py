"""LiteLLMMcp: sunucu etkisiz kurulur, araçlar protokol ucundan (readOnlyHint), takım izni tam liste."""
import json

import httpx
import pytest

from hisar_core.errors import AppError
from portal_api.adapters.litellm_mcp import LiteLLMMcp


def _gw(handler):
    return LiteLLMMcp(httpx.AsyncClient(transport=httpx.MockTransport(handler)), base_url="http://l", master_key="mk")


async def test_create_server_is_inert_and_stores_secret_in_litellm():
    seen = {}

    def handler(r):
        seen.update(path=r.url.path, body=json.loads(r.content), auth=r.headers["authorization"])
        return httpx.Response(201, json={"server_id": "srv-9"})

    sid = await _gw(handler).create_server("hx_ik", "https://mcp.firma.com/", "bearer", "gizli", "İK (kurum-ici)")
    assert sid == "srv-9" and seen["path"] == "/v1/mcp/server" and seen["auth"] == "Bearer mk"
    assert seen["body"]["allow_all_keys"] is False and seen["body"]["transport"] == "http"
    assert seen["body"]["auth_type"] == "bearer_token" and seen["body"]["credentials"] == {"auth_value": "gizli"}
    assert "command" not in seen["body"] and "args" not in seen["body"]          # stdio asla


async def test_list_tools_reads_annotations_over_sse_and_strips_prefix():
    calls = []

    def handler(r):
        body = json.loads(r.content)
        calls.append((r.url.path, body.get("method"), r.headers.get("mcp-session-id")))
        if body.get("method") == "initialize":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {}}, headers={"mcp-session-id": "s1"})
        if body.get("method") == "tools/list":
            tools = [{"name": "hx_ik-oku", "description": "okur", "annotations": {"readOnlyHint": True, "title": "Oku"}},
                     {"name": "hx_ik-yaz", "description": "yazar", "annotations": {"readOnlyHint": False}},
                     {"name": "hx_ik-isaretsiz", "description": "?"}]
            return httpx.Response(200, text="event: message\ndata: " + json.dumps(
                {"jsonrpc": "2.0", "id": 2, "result": {"tools": tools}}) + "\n\n")
        return httpx.Response(202)

    tools = await _gw(handler).list_tools("hx_ik")
    assert [(t.name, t.read_only) for t in tools] == [("oku", True), ("yaz", False), ("isaretsiz", False)]
    assert tools[0].title == "Oku"
    assert calls[0][0] == "/hx_ik/mcp" and calls[-1] == ("/hx_ik/mcp", "tools/list", "s1")


async def test_list_tools_error_is_unreachable():
    handler = lambda r: httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "error": {"code": -1}})  # noqa: E731
    with pytest.raises(AppError) as e:
        await _gw(handler).list_tools("hx_ik")
    assert e.value.code == "mcp_unreachable"


async def test_team_permissions_overwrite_full_list():
    seen = {}

    def handler(r):
        seen.update(body=json.loads(r.content))
        return httpx.Response(200, json={})

    await _gw(handler).set_team_permissions("team-1", {"srv-1": ["oku"]})
    assert seen["body"] == {"team_id": "team-1", "object_permission": {
        "mcp_servers": ["srv-1"], "mcp_tool_permissions": {"srv-1": ["oku"]}}}


async def test_auth_rejected_by_server_is_explicit_not_empty_list():
    """LiteLLM sunucunun 401'ini boş araç listesi + _meta ile bildirir (ölçüldü): "araç yok" değil, kimlik hatası."""
    def handler(r):
        body = json.loads(r.content)
        if body.get("method") == "tools/list":
            meta = {"litellm.ai/server_outcomes": {"hx_ik": {"status": "auth_required", "http_status": 401}}}
            return httpx.Response(200, text="event: message\ndata: " + json.dumps(
                {"jsonrpc": "2.0", "id": 2, "result": {"_meta": meta, "tools": []}}) + "\n\n")
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {}})

    with pytest.raises(AppError) as e:
        await _gw(handler).list_tools("hx_ik")
    assert e.value.code == "mcp_auth_failed"


async def test_update_credentials_keeps_server_inert():
    seen = {}

    def handler(r):
        seen.update(method=r.method, path=r.url.path, body=json.loads(r.content))
        return httpx.Response(200, json={"server_id": "srv-9"})

    await _gw(handler).update_credentials("srv-9", "hx_ik", "https://mcp.firma.com/", "basic", "a@b.com:k", "İK")
    assert (seen["method"], seen["path"]) == ("PUT", "/v1/mcp/server")
    assert seen["body"]["server_id"] == "srv-9" and seen["body"]["allow_all_keys"] is False
    assert seen["body"]["auth_type"] == "basic" and seen["body"]["credentials"] == {"auth_value": "a@b.com:k"}
    assert seen["body"]["transport"] == "http"
