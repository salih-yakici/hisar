"""ADR-049: kurum kuralları ajanda — engel aracı çalıştırmaz ve modele nedeni söyler; onay kuralı API auto kipinde
de onay ister; kapsam (asistan, kanal); kuru çalıştırmada (değerlendirme) da uygulanır."""
import uuid
from dataclasses import replace

from modules.connections.contract import Condition, ToolRule
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import Library, Limits, ScriptedModel, Search, Store, answer, tool_call
from tests.modules.harness.test_mcp_write import ARGS, PORTAL, SAVER, WRITE_DEF, Client, Dir, Pending, ask
from tests.modules.harness.test_runs import API

SCRUM_ONLY = ToolRule(uuid.uuid4(), "Yalnızca SCRUM", "jira", "createJiraIssue",
                      (Condition("projectKey", "neq", "SCRUM"),), "deny", "Kayıtlar yalnızca SCRUM projesine açılır")


def runner(model, rules, definition=WRITE_DEF, client=None, pending=None):
    directory = Dir()
    directory.tool_rules = rules
    r = AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                    Store(StoredAssistant("jira-asistani", "Jira", definition, ())), {}, directory,
                    client or Client(), pending=pending or Pending(), checkpoints=checkpoints_of(SAVER), model_context=lambda role: 16384)
    return r, directory


async def test_deny_rule_blocks_call_and_tells_model():
    model = ScriptedModel(tool_call("jira__createJiraIssue", {**ARGS, "projectKey": "OPS"}),
                          answer("OPS projesine kayıt açamıyorum."))
    client, pending = Client(), Pending()
    r, directory = runner(model, [SCRUM_ONLY], client=client, pending=pending)
    out = await r.handle(PORTAL, ask())
    assert client.calls == [] and pending.proposed == 0                 # öneri bile açılmadı
    step = out.body["metadata"]["steps"][0]
    assert step["ok"] is False and step["error"] == "policy_denied" and "Yalnızca SCRUM" in step["message"]
    tool_msg = [m for m in model.calls[1][1]["messages"] if m["role"] == "tool"][-1]["content"]
    assert "kurum kuralı" in tool_msg and "SCRUM projesine" in tool_msg
    assert directory.recorded == [(SCRUM_ONLY.id, "createJiraIssue", "deny")]


async def test_matching_project_passes_to_normal_approval():
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS))
    pending = Pending()
    r, _ = runner(model, [SCRUM_ONLY], pending=pending)
    out = await r.handle(PORTAL, ask())
    assert out.body["metadata"]["pending_action"]["tool"] == "createJiraIssue" and pending.proposed == 1


async def test_approve_rule_overrides_api_auto_mode():
    auto = replace(WRITE_DEF, api_write="auto", api_auto_tools=("createJiraIssue",))
    big = ToolRule(uuid.uuid4(), "Büyük iş onaylı", "jira", "*", (Condition("summary", "contains", "acil"),),
                   "approve")
    client, pending = Client(), Pending()
    r, _ = runner(ScriptedModel(tool_call("jira__createJiraIssue", {**ARGS, "summary": "ACİL düzeltme"})), [big], auto,
                  client, pending)
    out = await r.handle(API, ask())
    assert client.calls == [] and out.body["metadata"]["pending_action"]["tool"] == "createJiraIssue"
    client2 = Client()
    r2, _ = runner(ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Açıldı.")), [big], auto, client2)
    await r2.handle(API, ask())
    assert len(client2.calls) == 1                                      # kural eşleşmedi: otomatik sürdü


async def test_scope_and_dry_run_channel():
    other = replace(SCRUM_ONLY, assistants=("baska-asistan",))
    client = Client()
    r, _ = runner(ScriptedModel(tool_call("jira__createJiraIssue", {**ARGS, "projectKey": "OPS"})), [other],
                  client=client)
    out = await r.handle(PORTAL, ask())
    assert out.body["metadata"]["pending_action"] is not None           # bu asistana uygulanmaz
    r, _ = runner(ScriptedModel(tool_call("jira__createJiraIssue", {**ARGS, "projectKey": "OPS"}), answer("x")),
                  [SCRUM_ONLY])
    out = await r.handle(PORTAL, ask(hisar_channel="eval", hisar_eval={"mocks": []}))
    assert out.body["metadata"]["steps"][0]["error"] == "policy_denied"  # değerlendirmede de engellenir


async def test_second_rule_marks_proposal_four_eyes_with_longer_ttl_and_blocks_api():
    """KK-B: "İkinci kişi onaylar" portal sohbetinde öneriyi dört gözlü yazar (kart bunu bilir; süre ikinci kişiye göre,
    onaylayıcılar kuraldan); API'de ikinci kişiye sorulamaz, işlem engellenir."""
    approver = str(uuid.uuid4())
    urgent = ToolRule(uuid.uuid4(), "Acil dört göz", "jira", "*", (Condition("summary", "contains", "acil"),),
                      "second", approvers=(approver,))
    pending = Pending()
    model = ScriptedModel(tool_call("jira__createJiraIssue", {**ARGS, "summary": "Acil yama"}))
    r = AgentRunner(model, Limits(mcp_action_ttl_s=900, four_eyes_action_ttl_s=86400), Search(), Library(),
                    ConcurrencyGate(), Store(StoredAssistant("jira-asistani", "Jira", WRITE_DEF, ())), {},
                    _dir([urgent]), Client(), pending=pending, checkpoints=checkpoints_of(SAVER), model_context=lambda role: 16384)
    out = await r.handle(PORTAL, ask())
    card = out.body["metadata"]["pending_action"]
    assert card["four_eyes"] is True and (pending.four_eyes, pending.approvers, pending.ttl) == (True, (approver,), 86400)
    normal = Pending()
    r, _ = runner(ScriptedModel(tool_call("jira__createJiraIssue", ARGS)), [urgent], pending=normal)
    out = await r.handle(PORTAL, ask())
    assert "four_eyes" not in out.body["metadata"]["pending_action"] and normal.four_eyes is False
    auto = replace(WRITE_DEF, api_write="auto", api_auto_tools=("createJiraIssue",))
    client = Client()
    r, _ = runner(ScriptedModel(tool_call("jira__createJiraIssue", {**ARGS, "summary": "acil"}), answer("Olmadı.")),
                  [urgent], auto, client)
    out = await r.handle(API, ask())
    assert client.calls == [] and out.body["metadata"]["steps"][0]["error"] == "policy_denied"


def _dir(rules):
    directory = Dir()
    directory.tool_rules = rules
    return directory
