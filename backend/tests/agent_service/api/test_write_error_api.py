"""Dış sözleşme (CY2 Y7, docs/03 agent-service): yazma yapılmış ya da cevapsız kalmış istek hata alırsa kod ve durum
aynı kalır; yanıt yinelenmemesini (`x-should-retry: false`) ve `write` satırını taşır. Yazmasız hatada ikisi de yok."""
import json
from dataclasses import replace

import httpx
import pytest

from apps.agent_service.dependencies import get_chat_service, get_run_service
from hisar_core.errors import AppError
from modules.harness.services.chat_service import ChatService
from modules.harness.services.run_service import RunService
from tests.modules.harness.test_agent_runner import ScriptedModel, answer, tool_call
from tests.modules.harness.test_mcp_write import ARGS, WRITE_DEF, Client, runner
from tests.modules.harness.test_runs import CRYPTO, Limits, Store, generated_files

from ..fakes import FakeTenantLimits
from .test_chat_api import FakeLiteLLM, _app

AUTH = {"Authorization": "Bearer sk-acme"}
MODEL = "assistant:jira-asistani"
AUTO = replace(WRITE_DEF, api_write="auto", api_auto_tools=("createJiraIssue",))
WRITE = tool_call("jira__createJiraIssue", ARGS, cid="w1")
TENANT_TEXT = "Bu konu kurum kuralımıza göre yanıtlanmaz."
TENANT_REFUSAL = [{"field": "rule", "issue": "X"}, {"field": "message", "issue": "tenant"}]


class NoReply(Client):
    async def call(self, *args, **kw):
        await super().call(*args, **kw)
        raise TimeoutError


class Fails(ScriptedModel):
    """Yazmadan sonraki model çağrısı `error` ile biter."""

    def __init__(self, *messages, error):
        super().__init__(*messages)
        self.error, self.left = error, len(messages)

    def _next(self):
        self.left -= 1
        if self.left < 0:
            raise self.error

    async def complete(self, *args, **kw):
        self._next()
        return await super().complete(*args, **kw)

    async def stream_chat(self, *args, **kw):
        self._next()
        return await super().stream_chat(*args, **kw)


async def _post(model, client, path="/v1/chat/completions", body=None, **extra):
    agent, app = runner(model, AUTO, client), _app(FakeLiteLLM())
    chat = ChatService(None, FakeTenantLimits())  # type: ignore[arg-type]
    chat.register_prefix("assistant:", agent.handle)
    app.dependency_overrides[get_chat_service] = lambda: chat
    service = RunService(Store(), agent.handle, Limits(), generated_files(), CRYPTO, None, None, None)
    app.dependency_overrides[get_run_service] = lambda: service
    async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://agent") as c:
        return await c.post(path, headers=AUTH, json={
            "model": MODEL, **(body or {"messages": [{"role": "user", "content": "Kayıt aç"}]}), **extra})


def _writes(error):
    return [d["issue"] for d in error.get("details") or [] if d["field"] == "write"]


@pytest.mark.parametrize("client,issue,said", [
    (Client, "done", "İşlem yapıldı"), (NoReply, "no_reply", "işlem yapılmış olabilir")])
@pytest.mark.parametrize("path,body", [("/v1/chat/completions", None), ("/v1/runs", {"input": "Kayıt aç"})])
async def test_empty_answer_after_a_write_must_not_be_retried(client, issue, said, path, body):
    r = await _post(ScriptedModel(WRITE, answer("")), client(), path, body)
    error = r.json()["error"]
    assert (r.status_code, error["code"], r.headers["x-should-retry"]) == (502, "empty_answer", "false")
    assert _writes(error) == [issue] and said in error["message"]


HALF = {"role": "assistant", "content": "Kaydı açıyo", "tool_calls": [
    {"id": "c1", "type": "function", "function": {"name": "jira__createJiraIssue", "arguments": '{"summary": '}}]}


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("path,body", [("/v1/chat/completions", None), ("/v1/runs", {"input": "Kayıt aç"})])
async def test_half_text_with_a_broken_call_is_an_empty_answer_on_every_endpoint(path, body, stream):
    """AHD: denemeler geçersiz çağrıyla biterse yarım metin cevap sayılmaz; dört uçta aynı kod."""
    client = Client()
    r = await _post(ScriptedModel(HALF), client, path, body, stream=stream)
    assert "empty_answer" in r.text and client.calls == [] and r.status_code == (200 if stream else 502)
    if stream:
        assert "[DONE]" not in r.text.split("empty_answer")[0] and '"completed"' not in r.text


async def test_unexpected_error_after_a_write_is_the_same_500_and_is_still_logged(caplog):
    r = await _post(Fails(WRITE, error=RuntimeError("gizli")), Client())
    error = r.json()["error"]
    assert (r.status_code, error["code"], r.headers["x-should-retry"]) == (500, "internal_error", "false")
    assert _writes(error) == ["done"] and "gizli" not in r.text and "http.unhandled_error" in caplog.text


async def test_error_without_a_write_is_unchanged():
    r = await _post(ScriptedModel(answer("")), Client())
    assert r.status_code == 502 and "x-should-retry" not in r.headers and "details" not in r.json()["error"]


async def test_tenants_own_refusal_text_is_not_touched():
    refusal = AppError("content_blocked", 400, TENANT_TEXT, list(TENANT_REFUSAL))
    r = await _post(Fails(WRITE, error=refusal), Client())
    error = r.json()["error"]
    assert (r.status_code, error["code"], error["message"]) == (400, "content_blocked", TENANT_TEXT)
    assert error["details"] == [*TENANT_REFUSAL, {"field": "write", "issue": "done"}]
    assert r.headers["x-should-retry"] == "false"


@pytest.mark.parametrize("error", [None, RuntimeError("gizli")])
@pytest.mark.parametrize("client,issue", [(Client, "done"), (NoReply, "no_reply")])
async def test_stream_error_event_carries_the_write_row(client, issue, error):
    model = Fails(WRITE, error=error) if error else ScriptedModel(WRITE, answer(""))
    r = await _post(model, client(), stream=True)
    events = [json.loads(line[6:]) for line in r.text.splitlines() if line.startswith("data: {")]
    (shown,) = [e["error"] for e in events if "error" in e]
    assert r.status_code == 200 and shown["code"] == ("internal_error" if error else "empty_answer")
    assert _writes(shown) == [issue] and "gizli" not in r.text


async def test_card_field_is_sent_only_with_the_warning():
    r = await _post(ScriptedModel(tool_call("jira__createJiraIssue", ARGS)), Client(), "/v1/runs", {"input": "Aç"})
    assert "outcome_unknown_before" not in r.text
