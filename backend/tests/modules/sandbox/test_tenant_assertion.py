"""SG F0.2: sandbox-service kurumu istek gövdesinden değil, agent-service'in imzalı kısa ömürlü bildiriminden okur.
Paylaşılan servis belirteci sızsa da başka kurum adına oturum açılamaz, komut çalıştırılamaz."""
import uuid
from types import SimpleNamespace

import httpx
from fastapi import FastAPI

from hisar_core import errors, tenant_assertion
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.sandbox.adapters.http_sandboxes import HttpSandboxes
from modules.sandbox.api import sessions
from modules.sandbox.contract import ExecOutcome

TENANT, OTHER = uuid.uuid4(), uuid.uuid4()
KEY, AUD = "k" * 32, "sandbox-service"


def test_assertion_carries_tenant_until_expiry_for_its_audience_only():
    token = tenant_assertion.sign(KEY, TENANT, AUD, now=1_000)
    assert tenant_assertion.verify(KEY, tenant_assertion.sign(KEY, TENANT, AUD), AUD) == TENANT
    assert tenant_assertion.verify(KEY, token, AUD) is None                              # süresi doldu
    fresh = tenant_assertion.sign(KEY, TENANT, AUD)
    assert tenant_assertion.verify("x" * 32, fresh, AUD) is None                         # başka anahtar
    assert tenant_assertion.verify(KEY, fresh, "rag-service") is None                    # başka hedef
    assert tenant_assertion.verify(KEY, fresh + "x", AUD) is None and tenant_assertion.verify(KEY, "", AUD) is None


class Svc:
    runtime = "runc"

    def __init__(self):
        self.calls = []

    async def exec(self, tenant_id, session_id, argv, timeout_s):
        self.calls.append((tenant_id, session_id))
        return ExecOutcome(0, "ok", "", 1, False, False)

    async def close(self, tenant_id, session_id):
        self.calls.append((tenant_id, session_id))


def _app():
    app = FastAPI()
    errors.install(app, "sandbox-service", None)
    app.include_router(sessions.router)
    app.state.service_tokens, app.state.tenant_key, app.state.sessions = {"agent-service": "t" * 32}, KEY, Svc()
    return app


async def test_service_reads_tenant_from_assertion_not_from_body():
    app = _app()
    svc = app.state.sessions
    base = {SERVICE_TOKEN_HEADER: "t" * 32}
    signed = {**base, tenant_assertion.TENANT_ASSERTION_HEADER: tenant_assertion.sign(KEY, TENANT, AUD)}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://s") as c:
        r = await c.post("/v1/sessions/s1/exec", json={"tenant_id": str(TENANT), "argv": ["ls"]}, headers=base)
        assert r.status_code == 401                                                     # bildirim yok
        forged = {**base, tenant_assertion.TENANT_ASSERTION_HEADER: tenant_assertion.sign("x" * 32, TENANT, AUD)}
        assert (await c.post("/v1/sessions/s1/exec", json={"argv": ["ls"]}, headers=forged)).status_code == 401
        r = await c.post("/v1/sessions/s1/exec", json={"tenant_id": str(OTHER), "argv": ["ls"]}, headers=signed)
        assert r.status_code == 404 and svc.calls == []                                 # gövde bildirimle çelişir
        assert (await c.post("/v1/sessions/s1/exec", json={"argv": ["ls"]}, headers=signed)).status_code == 200
        assert (await c.delete(f"/v1/sessions/s1?tenant_id={OTHER}", headers=signed)).status_code == 404
        assert (await c.delete("/v1/sessions/s1", headers=signed)).status_code == 204
    assert svc.calls == [(TENANT, "s1"), (TENANT, "s1")]


async def test_client_signs_a_fresh_assertion_for_each_tenant_call():
    seen = []

    def server(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"exit_code": 0, "stdout": "", "stderr": "", "duration_ms": 1,
                                         "timed_out": False, "truncated": False})
    sandboxes = HttpSandboxes(httpx.AsyncClient(transport=httpx.MockTransport(server)), "http://s", "t" * 32, KEY)
    await sandboxes.exec(TENANT, "s1", ["ls"])
    (req,) = seen
    assert req.headers[SERVICE_TOKEN_HEADER] == "t" * 32
    assert tenant_assertion.verify(KEY, req.headers[tenant_assertion.TENANT_ASSERTION_HEADER], AUD) == TENANT
    _, headers = sandboxes.browser_endpoint(OTHER, "s2")
    assert tenant_assertion.verify(KEY, headers[tenant_assertion.TENANT_ASSERTION_HEADER], AUD) == OTHER


def test_no_sandbox_without_assertion_key():
    from apps.agent_service.dependencies import build_sandbox

    on = SimpleNamespace(sandbox_enabled=True, sandbox_service_url="http://s", sandbox_service_token="t",
                         sandbox_tenant_key=None)
    assert build_sandbox(on, None) is None
