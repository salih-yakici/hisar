"""ADR-072 / KK2: kullanıcı başına OAuth — saf kurallar (PKCE, dönüş yolu, kapsam) ve keşif / kayıt / kod değişimi
adaptörü sahte yetki sunucusuna karşı (vekil zorunluluğu, Atlassian gibi korunan kaynak meta verisi olmayan sunucu)."""
import base64
import hashlib
import json
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from hisar_core.errors import AppError
from modules.connections.adapters.http_oauth_server import HttpOAuthServer
from modules.connections.domain.oauth import (
    AuthServer,
    OAuthClient,
    authorize_url,
    clean_scopes,
    pkce,
    safe_return,
    user_server_name,
)

AS_META = {"issuer": "https://mcp.example.com", "authorization_endpoint": "https://mcp.example.com/v1/authorize",
           "token_endpoint": "https://mcp.example.com/v1/token", "registration_endpoint": "https://mcp.example.com/v1/register",
           "response_types_supported": ["code"], "code_challenge_methods_supported": ["S256"]}


def test_pkce_is_s256_of_verifier():
    verifier, challenge = pkce()
    assert 43 <= len(verifier) <= 128
    assert challenge == base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    assert pkce()[0] != verifier


@pytest.mark.parametrize("raw,expected", [
    ("/chat?asistan=jira", "/chat?asistan=jira"), ("/mcp/abc", "/mcp/abc"), (None, "/"), ("", "/"),
    ("https://kotu.example.com", "/"), ("//kotu.example.com", "/"), ("/x\n", "/x"), ("/a b", "/"),
    ("javascript:alert(1)", "/")])
def test_return_path_is_relative_only(raw, expected):
    assert safe_return(raw) == expected


def test_authorize_url_carries_pkce_state_and_resource():
    url = authorize_url("https://as.example.com/authorize?tenant=1", "cid", "https://portal/cb", "st", "ch",
                        ("read", "write"), "https://mcp.example.com/mcp")
    q = parse_qs(urlsplit(url).query)
    assert q["tenant"] == ["1"] and q["client_id"] == ["cid"] and q["state"] == ["st"]
    assert q["code_challenge_method"] == ["S256"] and q["scope"] == ["read write"]
    assert q["resource"] == ["https://mcp.example.com/mcp"]


def test_scopes_and_user_server_name():
    assert clean_scopes([" read ", "read", "write"]) == ("read", "write")
    with pytest.raises(AppError):
        clean_scopes(['a"b'])
    assert user_server_name("hacme_jira") == "hacme_jira_k"


def _server(handler, dev=frozenset()):
    seen: list[str] = []

    def egress(request):
        seen.append(f"vekil {request.url}")
        return handler(request)

    def direct(request):
        seen.append(f"doğrudan {request.url}")
        return handler(request)

    return HttpOAuthServer(httpx.AsyncClient(transport=httpx.MockTransport(egress)),
                           httpx.AsyncClient(transport=httpx.MockTransport(direct)), dev), seen


async def test_discovery_falls_back_to_root_metadata_like_atlassian():
    """Korunan kaynak meta verisi yok (404), 401'de resource_metadata yok: MCP 2025-03-26 kök yolu."""
    def handler(request):
        if request.method == "POST":
            return httpx.Response(401, headers={"WWW-Authenticate": 'Bearer realm="OAuth"'})
        if request.url.path == "/.well-known/oauth-authorization-server":
            return httpx.Response(200, json=AS_META)
        return httpx.Response(404)

    server, seen = _server(handler)
    found = await server.discover("https://mcp.example.com/v2/mcp")
    assert found.registration_endpoint == AS_META["registration_endpoint"]
    assert found.token_endpoint == AS_META["token_endpoint"] and found.resource is None
    assert all(s.startswith("vekil ") for s in seen)                     # her dış istek çıkış vekilinden


async def test_discovery_uses_protected_resource_metadata():
    def handler(request):
        if request.method == "POST":
            return httpx.Response(401, headers={
                "WWW-Authenticate": 'Bearer resource_metadata="https://mcp.example.com/.well-known/oauth-protected-resource/mcp"'})
        if request.url.path == "/.well-known/oauth-protected-resource/mcp":
            return httpx.Response(200, json={"resource": "https://mcp.example.com/mcp", "scopes_supported": ["r"],
                                             "authorization_servers": ["https://auth.example.com/realms/x"]})
        if request.url.host == "auth.example.com" and "oauth-authorization-server" in request.url.path:
            return httpx.Response(200, json={**AS_META, "issuer": "https://auth.example.com/realms/x"})
        return httpx.Response(404)

    found = await _server(handler)[0].discover("https://mcp.example.com/mcp")
    assert found.issuer == "https://auth.example.com/realms/x"
    assert found.resource == "https://mcp.example.com/mcp" and found.scopes == ("r",)


async def test_discovery_without_any_metadata_is_unsupported():
    server, _ = _server(lambda request: httpx.Response(404))
    with pytest.raises(AppError) as exc:
        await server.discover("https://mcp.example.com/mcp")
    assert exc.value.code == "mcp_oauth_unsupported"


async def test_plain_http_rejected_unless_dev_host_which_goes_direct():
    server, _ = _server(lambda request: httpx.Response(404))
    with pytest.raises(AppError):
        await server.discover("http://mcp.example.com/mcp")
    dev, seen = _server(lambda request: httpx.Response(404), frozenset({"mcp-demo"}))
    with pytest.raises(AppError):
        await dev.discover("http://mcp-demo:8000/mcp")
    assert seen and all(s.startswith("doğrudan ") for s in seen)


async def test_registration_sends_redirect_and_returns_client():
    bodies: list[dict] = []

    def handler(request):
        bodies.append(json.loads(request.content))
        return httpx.Response(201, json={"client_id": "c-1", "client_secret": "s-1", "redirect_uris": ["https://p/cb"]})

    meta = AuthServer(None, AS_META["authorization_endpoint"], AS_META["token_endpoint"], AS_META["registration_endpoint"])
    assert await _server(handler)[0].register(meta, "https://p/cb", "Hisar", ("read",)) == ("c-1", "s-1")
    assert bodies[0]["redirect_uris"] == ["https://p/cb"] and bodies[0]["scope"] == "read"
    assert set(bodies[0]["grant_types"]) == {"authorization_code", "refresh_token"}


async def test_registration_refused_or_missing_endpoint():
    meta = AuthServer(None, AS_META["authorization_endpoint"], AS_META["token_endpoint"], AS_META["registration_endpoint"])
    with pytest.raises(AppError) as exc:
        await _server(lambda request: httpx.Response(403, text="nope"))[0].register(meta, "https://p/cb", "H", ())
    assert exc.value.code == "mcp_oauth_registration_failed"
    with pytest.raises(AppError):
        await _server(lambda request: httpx.Response(201))[0].register(
            AuthServer(None, "https://a", "https://t", None), "https://p/cb", "H", ())


async def test_exchange_posts_verifier_and_hides_provider_body():
    forms: list[dict] = []

    def handler(request):
        forms.append(parse_qs(request.content.decode()))
        if forms[-1]["code"] == ["bad"]:
            return httpx.Response(400, json={"error": "invalid_grant", "secret": "sızmasın"})
        return httpx.Response(200, json={"access_token": "at", "refresh_token": "rt", "token_type": "Bearer",
                                         "expires_in": 3600, "scope": "read write"})

    client = OAuthClient(None, "https://as/a", "https://as.example.com/token", "dcr", "c-1", None)
    server = _server(handler)[0]
    tokens = await server.exchange(client, "s-1", "good", "ver", "https://p/cb", "https://mcp.example.com/mcp")
    assert (tokens.access_token, tokens.refresh_token, tokens.expires_in) == ("at", "rt", 3600)
    assert tokens.scopes == ("read", "write") and "at" not in repr(tokens)
    assert forms[0]["code_verifier"] == ["ver"] and forms[0]["client_secret"] == ["s-1"]
    assert forms[0]["resource"] == ["https://mcp.example.com/mcp"]
    with pytest.raises(AppError) as exc:
        await server.exchange(client, None, "bad", "ver", "https://p/cb", None)
    assert exc.value.code == "mcp_oauth_exchange_failed" and "sızmasın" not in exc.value.message
    assert "client_secret" not in forms[1]
