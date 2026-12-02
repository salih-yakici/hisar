"""Alt görev açıkken kökün yazması (KY, ADR-083 eki): kök bağlı sistem yazma aracını kanal izniyle alır ve onay
`WriteGate`'ten geçer; kökte tek kart; tarayıcı kökte salt okunur; `sub_task` açıklaması asistan talimatına öncelik
verir."""
import json
import uuid

from modules.harness.domain.subtask import INSTRUCTION_FIRST, tool_schema
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.subtask_tool import scoped_browser
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import Library, Limits, ScriptedModel, Search, Store, answer, tool_call
from tests.modules.harness.test_mcp_write import API, ARGS, PORTAL, SAVER, Client, Dir, Pending, ask
from tests.modules.harness.test_subtask import ORCH, RESULT, _names, base, skill


def _runner(model, client, pending):
    return AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                       Store(StoredAssistant("jira-asistani", "Jira", ORCH, ())), {"kayit": skill()}, Dir(), client,
                       pending=pending, checkpoints=checkpoints_of(SAVER), model_context=lambda role: 16384)


async def test_root_writes_itself_card_from_root_and_approval_runs_once():
    client, pending = Client(), Pending()
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Kayıt açıldı."))
    runner = _runner(model, client, pending)
    first = await runner.handle(PORTAL, ask(), run_id=uuid.uuid4())
    meta = first.body["metadata"]
    assert meta["pending_action"]["tool"] == "createJiraIssue" and client.calls == []
    assert meta["steps"][0]["tool"] == "mcp:Atlassian Cloud/createJiraIssue"        # alt görev değil, kök
    assert "Onaylı yazma araçları: createJiraIssue" in model.calls[0][1]["messages"][0]["content"]
    action = meta["pending_action"]["id"]
    second = await runner.handle(PORTAL, ask("Onaylıyorum", hisar_action={"id": action, "decision": "approve"}))
    assert second.body["metadata"]["action"] == {"id": action, "status": "approved"}
    assert client.calls == [("sk-chat", "hx_jira-createJiraIssue", ARGS)]             # tam bir kez
    assert second.body["choices"][0]["message"]["content"] == "Kayıt açıldı."


async def test_channel_without_write_gives_root_no_write_tool():
    """API'de yazma kapalı (varsayılan `api_write="off"`): kanal kararı orkestratör köküne de uygulanır."""
    model = ScriptedModel(answer("x"))
    await _runner(model, Client(), Pending()).handle(API, ask())
    assert "sub_task" in _names(model.calls[0]) and "jira__createJiraIssue" not in _names(model.calls[0])


def test_orchestrator_root_browser_stays_read_only():
    """K1: tarayıcıda yazma kökte kapalı; `subtasks` kapalı kökün tarayıcısı olduğu gibi kalır."""
    class Browser:
        def scoped(self, write):
            return ("scoped", write)

    own = Browser()
    assert scoped_browser(own, None, base(), "approve") == ("scoped", False)
    assert scoped_browser(own, None, base(subtasks=False), "approve") is own


async def test_root_write_and_writing_subtask_in_same_turn_make_one_card():
    """ADR-054: kök yazması ve yazma kapsamlı alt görev aynı turda — tek öneri; öteki yazma hakkı dolu iletisini alır."""
    both = {"role": "assistant", "content": None, "tool_calls": [
        {"id": "w1", "type": "function", "function": {"name": "jira__createJiraIssue", "arguments": json.dumps(ARGS)}},
        {"id": "s1", "type": "function", "function": {"name": "sub_task", "arguments": json.dumps(
            {"skill": "kayit", "task": "İkinci kaydı aç"})}}]}
    client, pending = Client(), Pending()
    model = ScriptedModel(both, tool_call("jira__createJiraIssue", ARGS | {"summary": "ikinci"}, cid="w2"),
                          tool_call("SubTaskResult", RESULT))
    out = await _runner(model, client, pending).handle(PORTAL, ask(), run_id=uuid.uuid4())
    (row,) = pending.rows.values()
    assert pending.proposed == 1 and row[3] == "w1" and client.calls == []             # kart kökün çağrısından
    assert out.body["metadata"]["pending_action"]["tool"] == "createJiraIssue"
    child_reply = [m["content"] for m in model.calls[2][1]["messages"] if m["role"] == "tool"][-1]
    assert "zaten onay bekleyen bir işlem var" in child_reply                       # alt görevin yazması öneri almaz


def test_subtask_description_gives_assistant_instruction_priority():
    description = tool_schema(base())["function"]["description"]
    assert INSTRUCTION_FIRST in description and "alt görev açma" in description
