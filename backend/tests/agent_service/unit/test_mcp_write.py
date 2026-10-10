"""Onaylı yazma (ADR-040): yazma aracı çağrısı çalışmaz, öneri olur; karar turunda onaysa çalışır, retse çalışmaz.
Yazma araçları yalnızca portal sohbetinde, kimliği bilinen kullanıcıya ve asistan izin verdiyse modele verilir."""
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from agent_service.domain.caller import CallerKey
from agent_service.ports import McpServer, McpToolSpec, PendingAction, StoredAssistant
from agent_service.services.agent_runner import AgentRunner, ConcurrencyGate
from agent_service.services.chat_service import ChatService
from hisar_core.assistants import Definition
from hisar_core.errors import AppError
from tests.agent_service.unit.test_agent_runner import (
    TENANT,
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    answer,
    tool_call,
)

PORTAL = CallerKey(key="sk-chat", tenant_id=TENANT, alias="acme/portal", team_id="t", purpose="portal-chat",
                   user="u-ayse")
API = CallerKey(key="sk-app", tenant_id=TENANT, alias="acme/app", team_id="t")
WRITE_DEF = Definition("medium", "Sen Jira asistanısın.", (), 0.1, mcp=("jira",), mcp_write=True)
SERVER = McpServer("jira", "Atlassian Cloud", "hx_jira", ("createJiraIssue",))
SPECS = [McpToolSpec("hx_jira-searchJiraIssuesUsingJql", "Ara", {"type": "object"}),
         McpToolSpec("hx_jira-createJiraIssue", "Kayıt aç", {"type": "object"})]
ARGS = {"projectKey": "SCRUM", "summary": "Hisar deneme"}


class Dir:
    async def approved(self, tenant_id, slugs):
        return [SERVER] if "jira" in slugs else []


class Client:
    def __init__(self):
        self.calls = []

    async def list_tools(self, caller):
        return list(SPECS)

    async def call(self, caller, name, arguments):
        self.calls.append((caller.key, name, arguments))
        return "SCRUM-12 oluşturuldu", False


class Pending:
    def __init__(self):
        self.rows, self.decided, self.failed_ids = {}, [], []

    async def propose(self, tenant_id, user, assistant_slug, connection_slug, tool, arguments, ttl_s):
        action = PendingAction(uuid.uuid4(), connection_slug, tool, arguments,
                               datetime.now(UTC) + timedelta(seconds=ttl_s))
        self.rows[action.id] = (user, assistant_slug, action)
        return action

    async def decide(self, tenant_id, action_id, user, assistant_slug, approve):
        row = self.rows.pop(action_id, None)
        if row is None or row[0] != user or row[1] != assistant_slug:
            raise AppError("mcp_action_not_found", 404, "x")
        self.decided.append((action_id, approve))
        return row[2]

    async def failed(self, tenant_id, action_id):
        self.failed_ids.append(action_id)


def runner(model, definition=WRITE_DEF, client=None, pending=None):
    return AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                       Store(StoredAssistant("jira-asistani", "Jira", definition, ())), {}, Dir(), client or Client(),
                       pending=pending or Pending())


def ask(text="SCRUM'a kayıt aç", **meta):
    return {"model": "assistant:jira-asistani", "messages": [{"role": "user", "content": text}],
            **({"metadata": meta} if meta else {})}


def tool_names(model, i=0):
    return [t["function"]["name"] for t in model.calls[i][1].get("tools") or []]


async def test_write_call_is_proposed_not_executed():
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Kaydı açmak için onayını bekliyorum."))
    client, pending = Client(), Pending()
    out = await runner(model, client=client, pending=pending).handle(PORTAL, ask())
    assert tool_names(model) == ["jira__searchJiraIssuesUsingJql", "jira__createJiraIssue"]
    assert "Onaylı yazma araçları: createJiraIssue" in model.calls[0][1]["messages"][0]["content"]
    assert client.calls == []                                                   # hiçbir şey yazılmadı
    meta = out.body["metadata"]
    proposed = meta["pending_action"]
    assert proposed["tool"] == "createJiraIssue" and proposed["connection"] == "Atlassian Cloud"
    assert proposed["arguments"] == ARGS
    assert meta["steps"] == [{"tool": "mcp:Atlassian Cloud/createJiraIssue", "arguments": {}, "ok": True,
                              "pending": True}]
    tool_reply = model.calls[1][1]["messages"][-1]
    assert tool_reply["role"] == "tool" and tool_reply["content"].startswith("İŞLEM YAPILMADI")
    assert out.body["choices"][0]["message"]["content"] == "Kaydı açmak için onayını bekliyorum."
    assert len(pending.rows) == 1


async def test_second_write_in_same_run_is_not_proposed():
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS),
                          tool_call("jira__createJiraIssue", ARGS | {"summary": "ikinci"}, cid="c2"), answer("x"))
    pending = Pending()
    await runner(model, pending=pending).handle(PORTAL, ask())
    assert len(pending.rows) == 1
    assert "zaten onay bekleyen" in model.calls[2][1]["messages"][-1]["content"]


async def test_approve_runs_tool_with_callers_key_and_model_reports():
    pending, client = Pending(), Client()
    first = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Onayını bekliyorum."))
    out = await runner(first, client=client, pending=pending).handle(PORTAL, ask())
    action_id = out.body["metadata"]["pending_action"]["id"]
    model = ScriptedModel(answer("SCRUM-12 oluşturuldu."))
    done = await runner(model, client=client, pending=pending).handle(
        PORTAL, ask("Onaylıyorum", hisar_action={"id": action_id, "decision": "approve"}))
    assert client.calls == [("sk-chat", "hx_jira-createJiraIssue", ARGS)]         # ADR-009: müşterinin anahtarı
    sent = model.calls[0][1]["messages"]
    assert sent[-2]["tool_calls"][0]["function"]["name"] == "jira__createJiraIssue"
    assert sent[-1] == {"role": "tool", "tool_call_id": sent[-2]["tool_calls"][0]["id"],
                        "content": "[sonuç]\nSCRUM-12 oluşturuldu"}
    meta = done.body["metadata"]
    assert meta["action"] == {"id": action_id, "status": "approved"}
    assert meta["steps"][0]["ok"] and "pending_action" not in meta
    assert done.body["choices"][0]["message"]["content"] == "SCRUM-12 oluşturuldu."   # dayanaklı (koruma yok)


async def test_reject_does_not_run_tool():
    pending, client = Pending(), Client()
    out = await runner(ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Onay?")),
                       client=client, pending=pending).handle(PORTAL, ask())
    action_id = out.body["metadata"]["pending_action"]["id"]
    model = ScriptedModel(answer("Tamam, kayıt açılmadı."))
    done = await runner(model, client=client, pending=pending).handle(
        PORTAL, ask("Vazgeçtim", hisar_action={"id": action_id, "decision": "reject"}))
    assert client.calls == []
    assert "onaylamadı" in model.calls[0][1]["messages"][-1]["content"]
    meta = done.body["metadata"]
    assert meta["action"]["status"] == "rejected" and meta["steps"][0]["error"] == "rejected"
    assert done.body["choices"][0]["message"]["content"] == "Tamam, kayıt açılmadı."


async def test_other_user_cannot_decide():
    pending = Pending()
    out = await runner(ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("x")),
                       pending=pending).handle(PORTAL, ask())
    action_id = out.body["metadata"]["pending_action"]["id"]
    with pytest.raises(AppError) as exc:
        await runner(ScriptedModel(answer("x")), pending=pending).handle(
            replace(PORTAL, user="u-mehmet"), ask("Onaylıyorum", hisar_action={"id": action_id, "decision": "approve"}))
    assert exc.value.code == "mcp_action_not_found"


@pytest.mark.parametrize("caller,meta,definition", [
    (API, {}, WRITE_DEF),                                                    # müşteri uygulaması
    (replace(PORTAL, purpose="embed", user=None, embed_assistant="jira-asistani"), {}, WRITE_DEF),   # gömme
    (PORTAL, {"hisar_channel": "eval"}, WRITE_DEF),                          # değerlendirme koşusu
    (replace(PORTAL, user=None), {}, WRITE_DEF),                             # kimliksiz eski anahtar
    (PORTAL, {}, replace(WRITE_DEF, mcp_write=False)),                       # asistan izin vermedi
])
async def test_write_tools_hidden_outside_portal_chat(caller, meta, definition):
    model = ScriptedModel(answer("x"))
    await runner(model, definition=definition).handle(caller, ask(**meta))
    assert tool_names(model) == ["jira__searchJiraIssuesUsingJql"]


async def test_decision_from_api_key_is_ignored_and_never_runs():
    client = Client()
    model = ScriptedModel(answer("x"))
    await runner(model, client=client).handle(API, ask(hisar_action={"id": str(uuid.uuid4()), "decision": "approve"}))
    assert client.calls == []


async def test_passthrough_rejects_mcp_tool_type():
    class Models:
        async def complete(self, caller, body):  # pragma: no cover
            raise AssertionError

    service = ChatService(Models(), Limits())
    with pytest.raises(AppError) as exc:
        await service.run(API, {"model": "bp-qwen", "messages": [{"role": "user", "content": "x"}],
                                "tools": [{"type": "mcp", "server_url": "litellm_proxy", "require_approval": "never"}]})
    assert exc.value.code == "validation_error"


async def test_write_channel_limit_is_explained_to_model():
    """Gömülü pencere / API: yazma aracı yok; model değişikliğin nerede yapılabildiğini söyler, uydurmaz."""
    model = ScriptedModel(answer("x"))
    await runner(model).handle(API, ask("Kaydın adını değiştir"))
    assert "yalnızca kurum portalının Sohbet ekranında" in model.calls[0][1]["messages"][0]["content"]
    model = ScriptedModel(answer("x"))
    await runner(model).handle(PORTAL, ask("Kaydın adını değiştir"))
    assert "yalnızca kurum portalının Sohbet ekranında" not in model.calls[0][1]["messages"][0]["content"]
