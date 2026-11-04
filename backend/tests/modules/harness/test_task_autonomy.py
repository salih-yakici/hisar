"""Kademe 3 (OT O3, ADR-075): görevde `auto` kuralına uyan yazma onaysız çalışır ve kaydedilir; uymayan, kurum
kimlikli bağlantıdaki, bütçesi dolan ya da tekrar eden yazma onaya düşer. Kural sırası: `deny` / `approve` önce."""
import json
import uuid
from dataclasses import replace

from modules.connections.contract import Condition, ToolRule
from modules.harness.domain.caller import CallerKey
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import (
    TENANT,
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    answer,
    tool_call,
)
from tests.modules.harness.test_mcp_write import ARGS, SAVER, SERVER, WRITE_DEF, Client, Dir, Pending, ask

TASK = str(uuid.uuid4())
AUTO_RULE = ToolRule(uuid.uuid4(), "SCRUM kendisi", "jira", "createJiraIssue",
                     (Condition("projectKey", "eq", "SCRUM"),), "auto", channels=("task",))


def caller(level=3):
    return CallerKey(key="sk-task", tenant_id=TENANT, alias="acme/task", team_id="t", purpose="task", user="u-ayse",
                     task_id=TASK, task_level=level)


class Autonomy:
    def __init__(self, blocked=None):
        self.blocked_reason, self.records, self.finished = blocked, [], []

    async def blocked(self, tenant_id, task_id, run_id, digest, per_run, per_day, dedupe_h):
        assert (per_run, per_day, dedupe_h) == (5, 50, 24)
        return self.blocked_reason

    async def record(self, tenant_id, task_id, run_id, connection, tool, digest, subject, assistant):
        self.records.append((str(task_id), connection, tool, len(digest), subject))
        return uuid.uuid4()

    async def finish(self, tenant_id, task_id, write_id, ok, failures_to_lower):
        self.finished.append((ok, failures_to_lower))
        return False


def runner(model, autonomy, identity="user", rules=(AUTO_RULE,), client=None, pending=None):
    directory = Dir()
    directory.tool_rules = list(rules)
    server = replace(SERVER, identity_mode=identity)

    async def approved(tenant_id, slugs):
        return [server] if "jira" in slugs else []
    directory.approved = approved
    return AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                       Store(StoredAssistant("jira-asistani", "Jira", WRITE_DEF, ())), {}, directory,
                       client or Client(), pending=pending or Pending(), checkpoints=checkpoints_of(SAVER),
                       autonomy=autonomy, model_context=lambda role: 16384)


async def _run(level=3, args=ARGS, **kw):
    model = ScriptedModel(tool_call("jira__createJiraIssue", args), answer("SCRUM-12 açıldı."))
    client, pending = Client(), Pending()
    autonomy = kw.pop("autonomy", Autonomy())
    out = await runner(model, autonomy, client=client, pending=pending, **kw).handle(
        caller(level), ask(), run_id=uuid.uuid4(), durable=True)
    return out, client, pending, autonomy


async def test_matching_write_runs_without_approval_and_is_recorded():
    out, client, pending, autonomy = await _run()
    assert len(client.calls) == 1 and pending.proposed == 0                  # onay yok, araç bir kez
    assert autonomy.records == [(TASK, "jira", "createJiraIssue", 64, "u-ayse")]
    assert autonomy.finished == [(True, 3)]
    step = out.body["metadata"]["steps"][0]
    assert step["auto"] is True and step["ok"] is True                         # geçmişte "Kendisi yaptı"


async def test_non_matching_org_identity_budget_and_level_fall_back_to_approval():
    for kw in ({"args": {**ARGS, "projectKey": "OPS"}},                      # kural tutmuyor
               {"identity": "tenant"},                                       # kurum kimliği (ADR-072 K1)
               {"autonomy": Autonomy(blocked="over_run")},                   # bütçe / tekrar
               {"level": 2}):                                                # kademe 2
        out, client, pending, autonomy = await _run(**kw)
        assert client.calls == [] and pending.proposed == 1, kw              # onay bekliyor
        assert autonomy.records == []


async def test_deny_rule_wins_over_auto():
    deny = ToolRule(uuid.uuid4(), "SCRUM yasak", "jira", "createJiraIssue", (Condition("projectKey", "eq", "SCRUM"),),
                    "deny", position=5)
    out, client, pending, autonomy = await _run(rules=(AUTO_RULE, deny))
    assert client.calls == [] and pending.proposed == 0 and autonomy.records == []
    assert out.body["metadata"]["steps"][0]["error"] == "policy_denied"


async def test_planning_and_memory_tools_only_in_autonomous_task():
    """OT O4: asistanda plan ve görev belleği açıksa kademe 3–4 görevde `write_todos`, `remember`, `recall`
    modele verilir; bellek görevin ad alanında kalır ve sonraki koşuda okunur. AM2: görev belleği ve plan her
    kademede (bellek yalnızca görevde; plan her kanalda, ayrı testte)."""
    from langgraph.store.memory import InMemoryStore

    from modules.studio.contract import Definition
    store = InMemoryStore()

    async def stores(tenant_id):
        return store
    definition = Definition("medium", "Sen not asistanısın.", (), 0.1, planning=True, task_memory=True)

    def build(model):
        return AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                           Store(StoredAssistant("jira-asistani", "Jira", definition, ())), {}, Dir(), Client(),
                           pending=Pending(), checkpoints=checkpoints_of(SAVER), stores=stores, model_context=lambda role: 16384)
    model = ScriptedModel(tool_call("remember", {"key": "SCRUM-1", "note": "kapatıldı"}), answer("Tamam."))
    await build(model).handle(caller(3), ask("Notu kaydet"), run_id=uuid.uuid4(), durable=True)
    names = [t["function"]["name"] for t in model.calls[0][1]["tools"]]
    assert {"write_todos", "remember", "recall"} <= set(names)
    assert (await store.aget(("task", TASK), "SCRUM-1")).value == {"note": "kapatıldı"}

    model = ScriptedModel(tool_call("recall", {}), answer("Biliyorum."))
    out = await build(model).handle(caller(4), ask("Ne yapmıştın?"), run_id=uuid.uuid4(), durable=True)
    assert "SCRUM-1: kapatıldı" in model.calls[1][1]["messages"][-1]["content"]
    assert out.body["metadata"]["steps"][0]["tool"] == "recall"

    model = ScriptedModel(answer("Merhaba."))
    await build(model).handle(caller(2), ask("Merhaba"), run_id=uuid.uuid4(), durable=True)
    names = {t["function"]["name"] for t in model.calls[0][1].get("tools") or []}
    assert {"write_todos", "remember", "recall"} <= names
    assert "görev belleğinde" in model.calls[0][1]["messages"][0]["content"]       # ortam talimatı (AM2)


async def test_plan_in_portal_chat_is_kept_in_state_and_shown_as_step():
    """AM2: planlama açık asistanda portal sohbetinde de `write_todos` verilir; çerçevenin aracı durumu günceller
    (adım katmanı yanıtı metne çevirmez), adım plan maddeleriyle portala gider. Planlama kapalıysa araç yok."""
    from modules.studio.contract import Definition
    from tests.modules.harness.test_mcp_write import PORTAL
    todos = [{"content": "Bülteni oku", "status": "completed"}, {"content": "Envanterle karşılaştır",
                                                                 "status": "in_progress"}, {"content": "x" * 300}]

    def build(model, planning=True):
        definition = Definition("medium", "Sen analistsin.", (), 0.1, planning=planning)
        return AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                           Store(StoredAssistant("jira-asistani", "Jira", definition, ())), {}, Dir(), Client(),
                           pending=Pending(), checkpoints=checkpoints_of(SAVER), model_context=lambda role: 16384)
    model = ScriptedModel(tool_call("write_todos", {"todos": todos}), answer("Plan hazır."))
    out = await build(model).handle(PORTAL, ask("Bülteni incele"))
    assert "write_todos" in [t["function"]["name"] for t in model.calls[0][1]["tools"]]
    schema = next(t for t in model.calls[0][1]["tools"] if t["function"]["name"] == "write_todos")
    assert len(json.dumps(schema, ensure_ascii=False)) < 2000                  # varsayılan metin 4500 karakter (AM)
    step = out.body["metadata"]["steps"][0]
    assert step["tool"] == "write_todos" and step["ok"]
    assert [t["status"] for t in step["arguments"]["todos"]] == ["completed", "in_progress", "pending"]
    assert len(step["arguments"]["todos"][2]["content"]) == 200
    tool_reply = model.calls[1][1]["messages"][-1]
    assert tool_reply["role"] == "tool" and "Command" not in str(tool_reply["content"])

    model = ScriptedModel(answer("Merhaba."))
    await build(model, planning=False).handle(PORTAL, ask("Merhaba"))
    assert "write_todos" not in {t["function"]["name"] for t in model.calls[0][1].get("tools") or []}
