"""ADR-051 köprü: MCP uçları (belirteç, tools/list, tools/call), istek kurma ve kimlik, yıkıcı işlem reddi, hata
metni, yanıt sınırı, servis uçları."""
import json
import uuid
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from hisar_core import errors
from hisar_core.limits import Limit
from modules.connections.adapters.http_caller import HttpApiCaller
from modules.connections.api import bridge_admin as admin
from modules.connections.api import bridge_mcp as mcp
from modules.connections.contract import MCP_NO_REPLY, MCP_OUTCOME_META
from modules.connections.domain.api_tools import bridge_token, manual_operation
from modules.connections.ports import ApiCall, ApiTarget
from modules.connections.services.bridge import BridgeService

TENANT, CONN, OTHER = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
SECRET = "k" * 40
PORTAL_TOKEN = "p" * 32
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
    def __init__(self, auth="api_key_header", *, active=True, closed=()):
        self.target_ = ApiTarget("https://ik.firma.com.tr/api", auth, "X-API-Key", "gizli", active=active)
        self.closed, self.recorded, self.broken = closed, [], False

    async def target(self, tenant_id, connection_id):
        return self.target_ if (tenant_id, connection_id) == (TENANT, CONN) else None

    async def operations(self, tenant_id, connection_id):
        return OPS if (tenant_id, connection_id) == (TENANT, CONN) else []

    async def call(self, tenant_id, connection_id, name):
        target = await self.target(tenant_id, connection_id)
        op = next((o for o in await self.operations(tenant_id, connection_id) if o.name == name), None)
        return ApiCall(target, op, name not in self.closed) if target and op else None

    async def record_health(self, tenant_id, connection_id, seen, health, *, every_s):
        if self.broken:
            raise RuntimeError("yazılamadı")
        self.recorded.append((seen.name, health, every_s))
        return True


class Limits:
    async def effective(self, tenant_id):
        return {Limit.API_CALL_TIMEOUT_S: 5, Limit.API_RESPONSE_MAX_BYTES: 64, Limit.CONNECTION_SLOW_MS: 3000,
                Limit.CONNECTION_CHECK_TIMEOUT_S: 1}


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
def app():
    seen: list[httpx.Request] = []
    a = FastAPI()
    errors.install(a, "api-bridge")
    a.include_router(mcp.router)
    a.include_router(admin.router)
    client = httpx.AsyncClient(transport=customer(seen))
    a.state.bridge = BridgeService(Store(), HttpApiCaller(client), Limits())
    a.state.seen = seen
    a.state.bridge_secret, a.state.spec_fetch_max_bytes = SECRET, 2_000_000
    a.state.service_tokens = {"portal-api": PORTAL_TOKEN}
    a.state.mcp = mcp.session_manager(["b"])          # run() testin kendi görevinde (anyio iptal kapsamı)
    return a


@asynccontextmanager
async def mcp_session(app, connection=CONN):
    """Resmî MCP istemcisi (harness'in ve LiteLLM'in konuştuğu protokol) ASGI üzerinden."""
    headers = {"Authorization": f"Bearer {bridge_token(SECRET, TENANT, connection)}"}
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://b", headers=headers) as http, \
            streamable_http_client(f"http://b/t/{TENANT}/c/{connection}/mcp", http_client=http) as (r, w, _), \
            ClientSession(r, w) as session:
        await session.initialize()
        yield session


def rpc(method, params=None, mid=1):
    return {"jsonrpc": "2.0", "id": mid, "method": method, **({"params": params} if params else {})}


async def test_token_is_per_connection(app):
    async with app.state.mcp.run(), AsyncClient(transport=ASGITransport(app=app), base_url="http://b") as c:
        url = f"/t/{TENANT}/c/{CONN}/mcp"
        assert (await c.post(url, json=rpc("tools/list"))).status_code == 401
        wrong = bridge_token(SECRET, TENANT, OTHER)                 # başka bağlantının belirteci geçmez
        assert (await c.post(url, json=rpc("tools/list"), headers={"Authorization": f"Bearer {wrong}"})
                ).status_code == 401


async def test_list_and_call_through_mcp(app):
    async with app.state.mcp.run(), mcp_session(app) as session:
        tools = {t.name: t for t in (await session.list_tools()).tools}
        assert tools["izin_bakiyesi"].annotations.readOnlyHint is True
        assert tools["talep_sil"].annotations.destructiveHint is True
        out = await session.call_tool("izin_bakiyesi", {"no": "1001"})
        assert out.isError is False and '"kalan": 14' in out.content[0].text
        sent = app.state.seen[-1]
        assert sent.headers["X-API-Key"] == "gizli" and "gizli" not in str(sent.url)       # başlıkta, adreste değil
        out = await session.call_tool("talep_olustur", {"body": {"gun": 3}})
        assert json.loads(app.state.seen[-1].content) == {"gun": 3}
        assert not out.isError and len(out.content[0].text) < 120                         # yanıt sınırı (64 B)
        out = await session.call_tool("izin_bakiyesi", {})
        assert out.isError and "Eksik parametre" in out.content[0].text
        out = await session.call_tool("talep_sil", {"id": "1"})                             # yıkıcı: çalıştırılmaz
        assert out.isError and "Yıkıcı işlem çalıştırılamaz" in out.content[0].text
        async with mcp_session(app, OTHER) as other:
            assert (await other.list_tools()).tools == []                                   # başka bağlantı boş


class Broken(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield b'{"id"'
        raise httpx.ReadError("x")


@pytest.mark.parametrize(("answer", "marked", "health"), [
    *((e("x"), False, "unreachable") for e in (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout,
                                               httpx.ProxyError)),
    *((e("x"), True, "unreachable") for e in (httpx.ReadTimeout, httpx.WriteTimeout, httpx.ReadError,
                                              httpx.WriteError, httpx.RemoteProtocolError)),
    (httpx.Response(201, stream=Broken()), True, "unreachable"),        # yanıt yarıda koptu
    (httpx.Response(400, text="gun zorunlu"), False, None), (httpx.Response(503, text="bakım"), False, "unreachable"),
    (httpx.Response(504), False, "unreachable"), (httpx.Response(201, json={"id": 7}), False, "ok")])
async def test_only_a_sent_and_unanswered_request_is_marked(app, answer, marked, health):
    """CY2 Y1 (D4, G2): istek gittiyse ve cevap gelmediyse `no_reply`; gitmeyen istek ve sistemin kendi hatası işaretsiz.
    Tek dış çağrı; sağlık kaydı değişmez."""
    calls = []

    def handler(request):
        calls.append(request)
        if isinstance(answer, Exception):
            raise answer
        return answer
    store = Store()
    app.state.bridge = BridgeService(store, HttpApiCaller(httpx.AsyncClient(transport=httpx.MockTransport(handler))),
                                     Limits())
    async with app.state.mcp.run(), mcp_session(app) as session:
        out = await session.call_tool("talep_olustur", {"body": {"gun": 3}})
    assert (out.meta or {}).get(MCP_OUTCOME_META) == (MCP_NO_REPLY if marked else None)
    assert len(calls) == 1 and out.isError is (health != "ok")
    assert [h.status for _, h, _ in store.recorded] == ([health] if health else [])


async def test_unsent_request_is_not_marked(app):
    async with app.state.mcp.run(), mcp_session(app) as session:
        for name, arguments in (("talep_olustur", {}), ("talep_sil", {"id": "1"}), ("yok", {})):
            out = await session.call_tool(name, arguments)
            assert out.isError and not out.meta
    assert app.state.seen == []


async def test_too_long_list_and_dot_segments_send_nothing(monkeypatch):
    """A-T7, G-T7: sınırı aşan liste kesilmez, yol dışına çıkan değer gitmez; müşteri sistemine istek yok."""
    seen: list[httpx.Request] = []
    monkeypatch.setattr(f"{__name__}.OPS", [*OPS, manual_operation({
        "method": "get", "path": "/stok", "name": "stok", "description": "Ürün kodlarına göre güncel stok miktarını verir.",
        "params": [{"name": "kod", "in": "query", "type": "array"}]})])
    bridge = BridgeService(Store(), HttpApiCaller(httpx.AsyncClient(transport=customer(seen))), Limits())
    text, error, _ = await bridge.call(TENANT, CONN, "stok", {"kod": ["x"] * 51})
    assert error and "en çok 50 değer" in text
    text, error, _ = await bridge.call(TENANT, CONN, "izin_bakiyesi", {"no": "%2e%2e"})
    assert error and seen == []


async def test_mcp_rejects_foreign_host():
    """DNS rebinding koruması: Host başlığı köprünün iç adı değilse reddedilir."""
    a = FastAPI()
    errors.install(a, "api-bridge")
    a.include_router(mcp.router)
    a.state.bridge_secret, a.state.bridge = SECRET, None
    a.state.mcp = mcp.session_manager(["api-bridge:8500"])
    async with a.state.mcp.run(), AsyncClient(transport=ASGITransport(app=a), base_url="http://kotu") as c:
        r = await c.post(f"/t/{TENANT}/c/{CONN}/mcp", json=rpc("tools/list"),
                         headers={"Authorization": f"Bearer {bridge_token(SECRET, TENANT, CONN)}",
                                  "Accept": "application/json, text/event-stream"})
        assert r.status_code in (400, 421)


async def test_admin_endpoints_need_service_token(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://b") as c:
        r = await c.post(f"/t/{TENANT}/c/{CONN}/try", json={"name": "izin_bakiyesi", "arguments": {"no": "9"}})
        assert r.status_code == 401
        # SG F1.4: bağlantı belirteçlerinin türetme anahtarı servis belirteci olarak geçmez
        r = await c.post(f"/t/{TENANT}/c/{CONN}/try", json={"name": "izin_bakiyesi", "arguments": {"no": "9"}},
                         headers={"x-hisar-service-token": SECRET})
        assert r.status_code == 401
        r = await c.post(f"/t/{TENANT}/c/{CONN}/try", json={"name": "izin_bakiyesi", "arguments": {"no": "9"}},
                         headers={"x-hisar-service-token": PORTAL_TOKEN})
        assert r.json() == {"text": "HTTP 404\nyok", "is_error": True}


async def test_caller_auth_variants_and_scheme():
    seen: list[httpx.Request] = []
    caller = HttpApiCaller(httpx.AsyncClient(transport=customer(seen)), frozenset({"mcp-demo"}))
    from modules.connections.domain.api_tools import Request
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
