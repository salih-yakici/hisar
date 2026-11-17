"""TA: tarayıcılı oturumun MCP geçidi — servis belirteci zorunlu, istek kurumun pod'una aktarılır, yalnızca MCP
başlıkları geçer, yanıt akış olarak döner; başka kurumun oturumu bulunmaz."""
import uuid

import httpx
from fastapi import FastAPI

from hisar_core import errors, tenant_assertion
from hisar_core.errors import AppError
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.sandbox.adapters.mcp_relay import HttpMcpRelay
from modules.sandbox.api import sessions

TENANT = uuid.uuid4()
KEY = "k" * 32


def _assert() -> dict[str, str]:
    """Her testte taze imza (bildirim 5 dk geçerli; modül yüklenirken imzalansa uzun takımda süresi dolar)."""
    return {tenant_assertion.TENANT_ASSERTION_HEADER: tenant_assertion.sign(KEY, TENANT, "sandbox-service")}


class Sessions:
    def __init__(self):
        self.stored = {}

    async def browser_session(self, tenant_id, session_id):
        return self.stored.get(session_id)

    async def remember_browser_session(self, tenant_id, session_id, mcp_session):
        self.stored[session_id] = mcp_session

    async def browser_url(self, tenant_id, session_id):
        if tenant_id != TENANT:
            raise AppError("sandbox_session_not_found", 404, "yok")
        return f"http://10.42.0.7:8931/mcp?s={session_id}"


def _app(seen):
    def pod(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, headers={"content-type": "text/event-stream", "mcp-session-id": "m1",
                                            "x-ic": "gizli"}, content=b"event: message\ndata: {}\n\n")
    app = FastAPI()
    errors.install(app, "sandbox-service", None)
    app.include_router(sessions.router)
    app.state.service_tokens, app.state.tenant_key, app.state.sessions = {"agent-service": "t" * 32}, KEY, Sessions()
    app.state.relay = HttpMcpRelay(httpx.AsyncClient(transport=httpx.MockTransport(pod)))
    return app


async def test_relay_forwards_mcp_to_the_tenants_pod():
    seen = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=_app(seen)), base_url="http://s") as c:
        url = f"/v1/sessions/s-abc/mcp?tenant_id={TENANT}"
        assert (await c.post(url, content=b"{}")).status_code == 401                     # belirteç yok
        h = {SERVICE_TOKEN_HEADER: "t" * 32, "content-type": "application/json", "accept": "text/event-stream",
             "mcp-session-id": "m1", "cookie": "x=1"}
        assert (await c.post(url, content=b"{}", headers=h)).status_code == 401           # kurum bildirimi yok
        h |= _assert()
        r = await c.post(url, content=b'{"jsonrpc":"2.0"}', headers=h)
        assert r.status_code == 200 and r.content.startswith(b"event: message")
        assert r.headers["mcp-session-id"] == "m1" and "x-ic" not in r.headers
        (req,) = seen
        assert str(req.url) == "http://10.42.0.7:8931/mcp?s=s-abc" and req.content == b'{"jsonrpc":"2.0"}'
        assert req.headers["mcp-session-id"] == "m1" and "cookie" not in req.headers
        assert SERVICE_TOKEN_HEADER.lower() not in {k.lower() for k in req.headers}         # belirteç pod'a gitmez
        assert tenant_assertion.TENANT_ASSERTION_HEADER not in req.headers
        other = await c.post(f"/v1/sessions/s-abc/mcp?tenant_id={uuid.uuid4()}", content=b"{}", headers=h)
        assert other.status_code == 404 and len(seen) == 1                                 # sorgu bildirimle çelişir
        forged = {**h, tenant_assertion.TENANT_ASSERTION_HEADER: tenant_assertion.sign(KEY, uuid.uuid4(),
                                                                                       "sandbox-service")}
        assert (await c.post("/v1/sessions/s-abc/mcp", content=b"{}", headers=forged)).status_code == 404
        assert len(seen) == 1                                                               # başka kurumun oturumu yok


async def test_relay_remembers_the_mcp_session_and_adds_it_to_later_calls():
    """Harness'ın bağlantısı koşu boyunca açık değil: başlatmada dönen oturum kimliği saklanır, sonraki (kimliksiz)
    isteklere eklenir — onayla duran koşu sürünce aynı sayfa."""
    seen = []
    app = _app(seen)
    h = {SERVICE_TOKEN_HEADER: "t" * 32, "content-type": "application/json", "accept": "text/event-stream", **_assert()}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://s") as c:
        url = f"/v1/sessions/s-abc/mcp?tenant_id={TENANT}"
        await c.post(url, content=b'{"method":"initialize"}', headers=h)
        assert "mcp-session-id" not in seen[0].headers and app.state.sessions.stored == {"s-abc": "m1"}
        await c.post(url, content=b'{"method":"tools/call"}', headers=h)
        assert seen[1].headers["mcp-session-id"] == "m1"
