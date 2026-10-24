"""TA: tarayıcılı oturumun MCP geçidi — servis belirteci zorunlu, istek kurumun pod'una aktarılır, yalnızca MCP
başlıkları geçer, yanıt akış olarak döner; başka kurumun oturumu bulunmaz."""
import uuid

import httpx
from fastapi import FastAPI

from hisar_core import errors
from hisar_core.errors import AppError
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.sandbox.adapters.mcp_relay import HttpMcpRelay
from modules.sandbox.api import sessions

TENANT = uuid.uuid4()


class Sessions:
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
    app.state.service_token, app.state.sessions = "t" * 32, Sessions()
    app.state.relay = HttpMcpRelay(httpx.AsyncClient(transport=httpx.MockTransport(pod)))
    return app


async def test_relay_forwards_mcp_to_the_tenants_pod():
    seen = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=_app(seen)), base_url="http://s") as c:
        url = f"/v1/sessions/s-abc/mcp?tenant_id={TENANT}"
        assert (await c.post(url, content=b"{}")).status_code == 401                     # belirteç yok
        h = {SERVICE_TOKEN_HEADER: "t" * 32, "content-type": "application/json", "accept": "text/event-stream",
             "mcp-session-id": "m1", "cookie": "x=1"}
        r = await c.post(url, content=b'{"jsonrpc":"2.0"}', headers=h)
        assert r.status_code == 200 and r.content.startswith(b"event: message")
        assert r.headers["mcp-session-id"] == "m1" and "x-ic" not in r.headers
        (req,) = seen
        assert str(req.url) == "http://10.42.0.7:8931/mcp?s=s-abc" and req.content == b'{"jsonrpc":"2.0"}'
        assert req.headers["mcp-session-id"] == "m1" and "cookie" not in req.headers
        assert SERVICE_TOKEN_HEADER.lower() not in {k.lower() for k in req.headers}         # belirteç pod'a gitmez
        other = await c.post(f"/v1/sessions/s-abc/mcp?tenant_id={uuid.uuid4()}", content=b"{}", headers=h)
        assert other.status_code == 404 and len(seen) == 1
