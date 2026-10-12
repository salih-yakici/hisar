"""ADR-051 köprü: MCP uçları (belirteç, tools/list, tools/call), istek kurma ve kimlik, yıkıcı işlem reddi, hata
metni, yanıt sınırı, servis uçları."""
import json
import uuid

import httpx
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from api_bridge.adapters.http_caller import HttpApiCaller
from api_bridge.api import admin, mcp
from api_bridge.config import get_bridge_settings
from api_bridge.ports import ApiTarget
from api_bridge.services.bridge import BridgeService
from hisar_core import errors
from hisar_core.api_tools import bridge_token, manual_operation
from hisar_core.limits import Limit

TENANT, CONN, OTHER = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
SECRET = "k" * 40
OPS = [manual_operation({"method": "get", "path": "/izin/{no}", "name": "izin_bakiyesi",
                         "description": "Personel numarasına göre kalan yıllık izin gününü getirir.",
                         "params": [{"name": "no", "in": "path"}]}),
       manual_operation({"method": "post", "path": "/talepler", "name": "talep_olustur",
                         "description": "Personel adına izin talebi oluşturur; gün sayısı ve personel numarası.",
                         "body": {"type": "object"}, "body_required": True}),
       manual_operation({"method": "delete", "path": "/talepler/{id}", "name": "talep_sil",
                         "description": "Talebi kalıcı olarak siler; geri alınamaz, onaylı yazmada da açılamaz.",
                         "params": [{"name": "id", "in": "path"}]})]


class Store:
    def __init__(self, auth="api_key_header"):
        self.target_ = ApiTarget("https://ik.firma.com.tr/api", auth, "X-API-Key", "gizli")

    async def target(self, tenant_id, connection_id):
        return self.target_ if (tenant_id, connection_id) == (TENANT, CONN) else None

    async def operations(self, tenant_id, connection_id):
        return OPS if (tenant_id, connection_id) == (TENANT, CONN) else []


class Limits:
    async def get(self, tenant_id, limit):
        return {Limit.API_CALL_TIMEOUT_S: 5, Limit.API_RESPONSE_MAX_BYTES: 64}[limit]


def customer(seen):
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/api/izin/1001":
            return httpx.Response(200, json={"kalan": 14})
        if request.url.path == "/api/talepler":
            return httpx.Response(201, json={"id": 7, "uzun": "x" * 500})
        return httpx.Response(404, text="yok")
    return httpx.MockTransport(handler)


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("API_BRIDGE_SECRET", SECRET)
    get_bridge_settings.cache_clear()
    seen: list[httpx.Request] = []
    a = FastAPI()
    errors.install(a, "api-bridge")
    a.include_router(mcp.router)
    a.include_router(admin.router)
    client = httpx.AsyncClient(transport=customer(seen))
    a.state.bridge = BridgeService(Store(), HttpApiCaller(client), Limits())
    a.state.seen = seen
    yield a
    get_bridge_settings.cache_clear()


def rpc(method, params=None, mid=1):
    return {"jsonrpc": "2.0", "id": mid, "method": method, **({"params": params} if params else {})}


async def test_token_is_per_connection(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://b") as c:
        url = f"/t/{TENANT}/c/{CONN}/mcp"
        assert (await c.post(url, json=rpc("tools/list"))).status_code == 401
        wrong = bridge_token(SECRET, TENANT, OTHER)                 # başka bağlantının belirteci geçmez
        assert (await c.post(url, json=rpc("tools/list"), headers={"Authorization": f"Bearer {wrong}"})
                ).status_code == 401


async def test_list_and_call_through_mcp(app):
    auth = {"Authorization": f"Bearer {bridge_token(SECRET, TENANT, CONN)}"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://b") as c:
        url = f"/t/{TENANT}/c/{CONN}/mcp"
        init = (await c.post(url, json=rpc("initialize", {"protocolVersion": "2025-03-26"}), headers=auth)).json()
        assert init["result"]["capabilities"] == {"tools": {}}
        assert (await c.post(url, json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                             headers=auth)).status_code == 202
        tools = {t["name"]: t for t in (await c.post(url, json=rpc("tools/list"), headers=auth)).json()["result"]["tools"]}
        assert tools["izin_bakiyesi"]["annotations"]["readOnlyHint"] is True
        assert tools["talep_sil"]["annotations"]["destructiveHint"] is True
        out = (await c.post(url, json=rpc("tools/call", {"name": "izin_bakiyesi", "arguments": {"no": "1001"}}),
                            headers=auth)).json()["result"]
        assert out["isError"] is False and '"kalan": 14' in out["content"][0]["text"]
        sent = app.state.seen[-1]
        assert sent.headers["X-API-Key"] == "gizli" and "gizli" not in str(sent.url)       # başlıkta, adreste değil
        out = (await c.post(url, json=rpc("tools/call", {"name": "talep_olustur", "arguments": {
            "body": {"gun": 3}}}), headers=auth)).json()["result"]
        assert json.loads(app.state.seen[-1].content) == {"gun": 3}
        assert not out["isError"] and len(out["content"][0]["text"]) < 120                   # yanıt sınırı (64 B)
        out = (await c.post(url, json=rpc("tools/call", {"name": "izin_bakiyesi", "arguments": {}}),
                            headers=auth)).json()["result"]
        assert out["isError"] and "Eksik parametre" in out["content"][0]["text"]
        err = (await c.post(url, json=rpc("tools/call", {"name": "talep_sil", "arguments": {"id": "1"}}),
                            headers=auth)).json()
        assert err["error"]["message"] == "Yıkıcı işlem çalıştırılamaz"
        none = (await c.post(f"/t/{TENANT}/c/{OTHER}/mcp", json=rpc("tools/list"),
                             headers={"Authorization": f"Bearer {bridge_token(SECRET, TENANT, OTHER)}"})).json()
        assert none["result"]["tools"] == []                                                  # başka bağlantı boş


async def test_admin_endpoints_need_service_token(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://b") as c:
        r = await c.post(f"/t/{TENANT}/c/{CONN}/try", json={"name": "izin_bakiyesi", "arguments": {"no": "9"}})
        assert r.status_code == 401
        r = await c.post(f"/t/{TENANT}/c/{CONN}/try", json={"name": "izin_bakiyesi", "arguments": {"no": "9"}},
                         headers={"x-hisar-service-token": SECRET})
        assert r.json() == {"text": "HTTP 404\nyok", "is_error": True}


async def test_caller_auth_variants_and_scheme():
    seen: list[httpx.Request] = []
    caller = HttpApiCaller(httpx.AsyncClient(transport=customer(seen)), frozenset({"mcp-demo"}))
    from hisar_core.api_tools import Request
    req = Request("GET", "https://ik.firma.com.tr/api/izin/1001", [], None)
    await caller.send(req, ApiTarget("x", "api_key_query", "anahtar", "s1"), 5, 100)
    assert seen[-1].url.params["anahtar"] == "s1"
    await caller.send(req, ApiTarget("x", "basic", None, "ali:sir"), 5, 100)
    assert seen[-1].headers["Authorization"] == "Basic YWxpOnNpcg=="
    await caller.send(req, ApiTarget("x", "bearer", None, "tok"), 5, 100)
    assert seen[-1].headers["Authorization"] == "Bearer tok"
    from hisar_core.errors import AppError
    with pytest.raises(AppError):
        await caller.send(Request("GET", "http://ik.firma.com.tr/x", [], None), ApiTarget("x", "none", None, None),
                          5, 100)
    await caller.send(Request("GET", "http://mcp-demo:8000/api/izin/1001", [], None),
                      ApiTarget("x", "none", None, None), 5, 100)                # geliştirme ana makinesi
