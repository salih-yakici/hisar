"""Kademe 3 (OT O3, ADR-075): görevde `auto` kuralına uyan yazma onaysız çalışır ve kaydedilir; uymayan, kurum
kimlikli bağlantıdaki, bütçesi dolan ya da tekrar eden yazma onaya düşer. Kural sırası: `deny` / `approve` önce."""
import uuid
from dataclasses import replace

from modules.connections.contract import Condition, ToolRule
from modules.harness.domain.caller import CallerKey
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from tests.agent_service.fakes import checkpoints_of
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
from tests.agent_service.unit.test_mcp_write import ARGS, SAVER, SERVER, WRITE_DEF, Client, Dir, Pending, ask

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
                       autonomy=autonomy)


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
