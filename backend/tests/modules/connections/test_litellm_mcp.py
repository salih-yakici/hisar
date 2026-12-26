"""LiteLLMMcp: sunucu etkisiz kurulur, araçlar protokol ucundan (readOnlyHint), takım izni tam liste."""
import asyncio
import json

import httpx
import pytest

from hisar_core.errors import AppError
from modules.connections.adapters.litellm_mcp import LiteLLMMcp

INIT = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "litellm",
                                                                                       "version": "1"}}


def _gw(handler):
    def mcp_handler(r):                       # MCP oturumu (H20 adım 6): GET akışı / DELETE sonlandırma, sonra POST
        return httpx.Response(405 if r.method == "GET" else 200) if r.method != "POST" else handler(r)

    def factory(headers=None, timeout=None, auth=None):
        return httpx.AsyncClient(transport=httpx.MockTransport(mcp_handler), headers=headers, timeout=timeout,
                                 auth=auth)
    return LiteLLMMcp(httpx.AsyncClient(transport=httpx.MockTransport(handler)), base_url="http://l", master_key="mk",
                      mcp_client_factory=factory)


def _rpc(body, result):
    return {"jsonrpc": "2.0", "id": body["id"], "result": result}


async def test_create_server_is_inert_and_stores_secret_in_litellm():
    seen = {}

    def handler(r):
        seen.update(path=r.url.path, body=json.loads(r.content), auth=r.headers["authorization"])
        return httpx.Response(201, json={"server_id": "srv-9"})

    await _gw(handler).create_server("srv-9", "hx_ik", "https://mcp.firma.com/", "bearer", "gizli", "İK (on-prem)")
    assert seen["body"]["server_id"] == "srv-9" and seen["path"] == "/v1/mcp/server" and seen["auth"] == "Bearer mk"
    assert seen["body"]["allow_all_keys"] is False and seen["body"]["transport"] == "http"
    assert seen["body"]["auth_type"] == "bearer_token" and seen["body"]["credentials"] == {"auth_value": "gizli"}
    assert "command" not in seen["body"] and "args" not in seen["body"]          # stdio asla


@pytest.mark.parametrize(("exists", "raised"), [(200, None), (404, "mcp_server_rejected")])
async def test_create_server_400_is_success_only_if_the_server_exists(exists, raised):
    """DZ3 A3: LiteLLM var olan kimlikte 400 döner (v1.103.4'te ölçüldü; v1.103.11'de tekrar kayıt canlı testte
    geçti) ama 400 başka doğrulama hatasında da döner; ileti okunmaz, varlık `GET /v1/mcp/server/{id}` ile sorulur
    (yeniden deneme güvenli)."""
    calls = []

    def handler(r):
        calls.append((r.method, r.url.path))
        if r.method == "POST":
            return httpx.Response(400, json={"detail": {"error": "her ileti"}})
        return httpx.Response(exists, json={"server_id": "c-1"})

    create = _gw(handler).create_server("c-1", "hx_ik", "https://mcp/", "none", None, "İK")
    if raised is None:
        await create
    else:
        with pytest.raises(AppError) as err:
            await create
        assert err.value.code == raised
    assert calls == [("POST", "/v1/mcp/server"), ("GET", "/v1/mcp/server/c-1")]


async def test_create_server_gateway_error_is_unavailable_without_lookup():
    calls = []

    def handler(r):
        calls.append(r.method)
        return httpx.Response(500)

    with pytest.raises(AppError) as err:
        await _gw(handler).create_server("c-1", "hx_ik", "https://mcp/", "none", None, "İK")
    assert err.value.code == "gateway_unavailable" and calls == ["POST"]


async def test_list_tools_reads_annotations_over_sse_and_strips_prefix():
    calls = []

    def handler(r):
        body = json.loads(r.content)
        calls.append((r.url.path, body.get("method"), r.headers.get("mcp-session-id")))
        if body.get("method") == "initialize":
            return httpx.Response(200, json=_rpc(body, INIT), headers={"mcp-session-id": "s1"})
        if body.get("method") == "tools/list":
            schema = {"type": "object"}
            tools = [{"name": "hx_ik-oku", "description": "okur", "inputSchema": schema,
                      "annotations": {"readOnlyHint": True, "title": "Oku"}},
                     {"name": "hx_ik-yaz", "description": "yazar", "inputSchema": schema,
                      "annotations": {"readOnlyHint": False}},
                     {"name": "hx_ik-isaretsiz", "description": "?", "inputSchema": schema}]
            return httpx.Response(200, text="event: message\ndata: " + json.dumps(_rpc(body, {"tools": tools}))
                                  + "\n\n", headers={"content-type": "text/event-stream"})
        return httpx.Response(202)

    tools = await _gw(handler).list_tools("hx_ik")
    assert [(t.name, t.read_only) for t in tools] == [("oku", True), ("yaz", False), ("isaretsiz", False)]
    assert tools[0].title == "Oku"
    assert calls[0][0] == "/hx_ik/mcp" and calls[-1] == ("/hx_ik/mcp", "tools/list", "s1")


async def test_list_tools_error_is_unreachable():
    def handler(r):
        body = json.loads(r.content)
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": body.get("id", 1),
                                         "error": {"code": -1, "message": "x"}})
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
                _rpc(body, {"_meta": meta, "tools": []})) + "\n\n", headers={"content-type": "text/event-stream"})
        if body.get("method") == "initialize":
            return httpx.Response(200, json=_rpc(body, INIT))
        return httpx.Response(202)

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


async def test_every_registration_uses_the_contract_timeout(monkeypatch):
    """CY2: geçidin kaydı ile harness'ın üst sınırı tek sabitten; biri değişince öteki geride kalmaz."""
    from modules.connections.adapters import litellm_mcp
    from modules.connections.domain.oauth import OAuthClient
    monkeypatch.setattr(litellm_mcp, "MCP_CALL_TIMEOUT_S", 17)
    sent = []

    def handler(r):
        sent.append(json.loads(r.content)["timeout"])
        return httpx.Response(201, json={})
    gw = _gw(handler)
    client = OAuthClient("https://as", "https://as/authorize", "https://as/token", "dcr", "cid", None, ("read",))
    await gw.create_server("s", "hx", "https://mcp/", "none", None, "x")
    await gw.update_credentials("s", "hx", "https://mcp/", "none", None, "x")
    await gw.create_oauth_server("s", "hx", "https://mcp/", client, None, "x")
    assert sent == [17, 17, 17]


async def test_oauth_server_is_inert_authorization_code():
    """ADR-072: kullanıcı başına OAuth sunucusu etkisiz kurulur; istemci bilgisi geçide (yenileme için)."""
    from modules.connections.domain.oauth import OAuthClient
    seen = {}

    def handler(r):
        seen.update(body=json.loads(r.content))
        return httpx.Response(201, json={"server_id": "srv-o"})

    client = OAuthClient("https://as", "https://as/authorize", "https://as/token", "dcr", "cid", None, ("read",))
    await _gw(handler).create_oauth_server("srv-o", "hx_jira_k", "https://mcp/", client, "sec", "Jira")
    body = seen["body"]
    assert body["server_id"] == "srv-o"
    assert body["allow_all_keys"] is False and body["auth_type"] == "oauth2"
    assert body["oauth2_flow"] == "authorization_code" and body["token_url"] == "https://as/token"
    assert body["credentials"] == {"client_id": "cid", "client_secret": "sec", "scopes": ["read"]}


async def test_user_token_stored_with_short_lived_user_key_then_key_deleted():
    """Geçidin ucu yalnızca çağıranın kimliğine yazar: kullanıcı kimlikli, yalnızca o sunucuya izinli, kısa ömürlü
    anahtar; iş bitince silinir. Belirteç yalnızca o istekte."""
    from modules.connections.domain.oauth import Tokens
    calls: list[tuple[str, dict, str]] = []

    def handler(r):
        body = json.loads(r.content) if r.content else {}
        calls.append((r.url.path, body, r.headers["authorization"]))
        if r.url.path == "/key/generate":
            return httpx.Response(200, json={"key": "sk-u", "token": "h-u"})
        return httpx.Response(200, json={})

    await _gw(handler).store_user_token("srv-o", "kc-sub", Tokens("at", "rt", 3600))
    gen, store, delete = calls
    assert gen[1]["user_id"] == "kc-sub" and gen[1]["object_permission"] == {"mcp_servers": ["srv-o"]}
    assert gen[1]["duration"] == "120s" and gen[2] == "Bearer mk"
    assert store[0] == "/v1/mcp/server/srv-o/oauth-user-credential" and store[2] == "Bearer sk-u"
    assert store[1] == {"access_token": "at", "refresh_token": "rt", "expires_in": 3600}
    assert delete[0] == "/key/delete" and delete[1] == {"keys": ["h-u"]}


async def test_user_token_revoked_by_admin_for_named_user():
    seen = {}

    def handler(r):
        seen.update(method=r.method, path=r.url.path, user=r.url.params.get("user_id"))
        return httpx.Response(200, json={})

    await _gw(handler).delete_user_token("srv-o", "kc-sub")
    assert seen == {"method": "DELETE", "path": "/v1/mcp/server/srv-o/oauth-user-credential", "user": "kc-sub"}


async def test_list_as_user_without_token_is_auth_required():
    """Kullanıcının belirteci yokken geçit oturum açılışında 401 döner (KK2 ölçümü) → "hesabını bağla"."""
    def handler(r):
        if r.url.path == "/key/generate":
            return httpx.Response(200, json={"key": "sk-u", "token": "h-u"})
        if r.url.path.endswith("/mcp"):
            return httpx.Response(401, json={"detail": "auth"})
        return httpx.Response(200, json={})

    with pytest.raises(AppError) as exc:
        await _gw(handler).list_tools_as("hx_jira_k", "srv-o", "kc-sub")
    assert exc.value.code == "mcp_user_auth_required"


def _listing(outcome, key="hx_ik"):
    def handler(r):
        body = json.loads(r.content)
        if body.get("method") == "tools/list":
            meta = {"_meta": {"litellm.ai/server_outcomes": {key: outcome}}} if outcome else {}
            return httpx.Response(200, json=_rpc(body, {**meta, "tools": []}))
        return httpx.Response(200, json=_rpc(body, INIT)) if body.get("method") == "initialize" else httpx.Response(202)
    return handler


@pytest.mark.parametrize(("outcome", "expected"), [
    ({"status": "ok", "tool_count": 0}, "ok"), ({"status": "auth_required", "http_status": 401}, "auth_required"),
    ({"status": "upstream_error", "http_status": 403}, "auth_required"), ({"status": "timeout"}, "timeout"),
    ({"status": "upstream_error", "http_status": 500}, "upstream_error"), ({"status": "internal"}, "internal")])
async def test_probe_returns_the_gateway_outcome(outcome, expected):
    probe = await _gw(_listing(outcome)).probe("hx_ik", 5)
    assert probe.outcome == expected and probe.latency_ms >= 0


@pytest.mark.parametrize("handler", [_listing(None), _listing({"status": "ok"}, key="baska"),
                                     lambda r: httpx.Response(503)])
async def test_probe_without_outcome_is_unmeasured(handler):
    """D9: sonuç kaydı yoksa boş liste "çalışıyor" sayılmaz; geçidin düşmesi sunucunun durumu değildir."""
    with pytest.raises(AppError) as e:
        await _gw(handler).probe("hx_ik", 5)
    assert e.value.code == "mcp_unreachable"


async def test_probe_timeout_is_unmeasured():
    async def slow(_):
        await asyncio.sleep(5)
        return httpx.Response(200)
    with pytest.raises(AppError) as e:
        await _gw(slow).probe("hx_ik", 0.05)
    assert e.value.code == "mcp_unreachable"
