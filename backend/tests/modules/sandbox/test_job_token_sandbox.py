"""SG F2 K3: sandbox-service kurumu istek gövdesinden değil, kasada imzalı iş belirtecinden okur. Servis belirteci
sızsa da başka kurum adına oturum açılamaz; sandbox imza üretemez (yalnızca açık anahtar)."""
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from hisar_core import errors
from hisar_core.errors import AppError
from hisar_core.job_token import JOB_TOKEN_HEADER
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.sandbox.adapters.http_sandboxes import HttpSandboxes
from modules.sandbox.api import sessions
from modules.sandbox.contract import ExecOutcome
from tests.core.test_job_token import OTHER, TENANT, jobs, verifier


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
    app.state.service_tokens, app.state.sessions = {"agent-service": "t" * 32}, Svc()
    app.state.job_tokens = verifier()
    return app


async def test_service_reads_tenant_from_job_token_not_from_body():
    app = _app()
    svc = app.state.sessions
    base = {SERVICE_TOKEN_HEADER: "t" * 32}
    signed = {**base, JOB_TOKEN_HEADER: await jobs().for_tenant(TENANT)}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://s") as c:
        r = await c.post("/v1/sessions/s1/exec", json={"tenant_id": str(TENANT), "argv": ["ls"]}, headers=base)
        assert r.status_code == 401                                                     # belirteç yok
        forged = {**base, JOB_TOKEN_HEADER: await jobs("yabanci").for_tenant(TENANT)}
        assert (await c.post("/v1/sessions/s1/exec", json={"argv": ["ls"]}, headers=forged)).status_code == 401
        r = await c.post("/v1/sessions/s1/exec", json={"tenant_id": str(OTHER), "argv": ["ls"]}, headers=signed)
        assert r.status_code == 404 and svc.calls == []                                 # gövde belirteçle çelişir
        assert (await c.post("/v1/sessions/s1/exec", json={"argv": ["ls"]}, headers=signed)).status_code == 200
        assert (await c.delete(f"/v1/sessions/s1?tenant_id={OTHER}", headers=signed)).status_code == 404
        assert (await c.delete("/v1/sessions/s1", headers=signed)).status_code == 204
    assert svc.calls == [(TENANT, "s1"), (TENANT, "s1")]


async def test_service_token_owner_must_match_job_token_signer():
    """agent-service'in servis belirteci runs-worker'ın imzasıyla (ya da tersi) geçmez."""
    app = _app()
    app.state.service_tokens = {"agent-service": "a" * 32, "runs-worker": "r" * 32}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://s") as c:
        for token, signer, ok in (("a" * 32, "sandbox-agent", 200), ("a" * 32, "sandbox-runs", 401),
                                  ("r" * 32, "sandbox-runs", 200), ("r" * 32, "sandbox-agent", 401)):
            h = {SERVICE_TOKEN_HEADER: token, JOB_TOKEN_HEADER: await jobs(signer).for_tenant(TENANT)}
            r = await c.post("/v1/sessions/s1/exec", json={"argv": ["ls"]}, headers=h)
            assert r.status_code == ok, (token[0], signer)


async def test_client_sends_job_token_of_each_tenant():
    seen = []

    def server(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"exit_code": 0, "stdout": "", "stderr": "", "duration_ms": 1,
                                         "timed_out": False, "truncated": False})
    sandboxes = HttpSandboxes(httpx.AsyncClient(transport=httpx.MockTransport(server)), "http://s", "t" * 32,
                              jobs(), timeout_s=30.0, open_timeout_s=180.0)
    await sandboxes.exec(TENANT, "s1", ["ls"])
    (req,) = seen
    assert req.headers[SERVICE_TOKEN_HEADER] == "t" * 32
    assert verifier().verify(req.headers[JOB_TOKEN_HEADER]) == TENANT
    _, headers = await sandboxes.browser_endpoint(OTHER, "s2")
    assert verifier().verify(headers[JOB_TOKEN_HEADER]) == OTHER


def test_no_sandbox_without_vault_signer(monkeypatch):
    from apps.agent_service.wiring import infra

    on = SimpleNamespace(sandbox_enabled=True, sandbox_service_url="http://s", sandbox_service_token="t")
    monkeypatch.setattr(infra, "make_signer", lambda key: None)
    assert infra.build_sandbox(on, None) is None


@pytest.mark.parametrize(("call", "text"), [
    (lambda b: b.open(TENANT, {}, 1), "Kod çalıştırma ortamına ulaşılamadı"),
    (lambda b: b.open(TENANT, {}, 1, ("a.com",), browser=True), "İç servis yanıtı kullanılamadı (HTTP 502)"),
    (lambda b: b.exec(TENANT, "s-1", ["ls"]), "İç servis yanıtı kullanılamadı (HTTP 502)")])
async def test_code_space_that_cannot_open_says_the_environment_is_unreachable(call, text):
    """CAK plan › Bozuk açılış: kullanıcıya var olan ileti; öteki çağrıların iletisi değişmedi."""
    down = httpx.MockTransport(lambda r: httpx.Response(502, json={"error": {"code": "sandbox_unavailable"}}))
    async with httpx.AsyncClient(transport=down) as client:
        with pytest.raises(AppError) as exc:
            await call(HttpSandboxes(client, "http://s", "t" * 32, jobs(), timeout_s=5.0, open_timeout_s=5.0))
    assert (exc.value.code, exc.value.status, exc.value.message) == ("sandbox_unavailable", 502, text)
