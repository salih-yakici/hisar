"""Alt görev (AM3, ADR-083): orkestratör + skill kapsamlı alt ajan: kapsam, kök ve alt görevde yazma (ADR-083 eki,
KY; ayrıntı test_subtask_write.py), tek kart, tipli sonuç, kurum sınırları; ayar kapalıyken değişiklik yok."""
import json
import uuid
from dataclasses import replace

from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.subtask import narrowed
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.subtask_tool import SubTaskResult, output_text
from modules.studio.contract import Definition, Skill
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_eval import VersionedStore
from tests.modules.harness.test_agent_eval import ask as eval_ask
from tests.modules.harness.test_agent_runner import Library, Limits, ScriptedModel, Search, Store, answer, tool_call
from tests.modules.harness.test_delegate_chain import StallingModel
from tests.modules.harness.test_mcp_write import ARGS, PORTAL, SAVER, WRITE_DEF, Client, Dir, Pending, ask


def skill(slug="kayit", scope=("connections_write",)):
    return Skill(slug, slug, "Genel", f"{slug} yöntemi", "YÖNTEM METNİ", kind="task", tool_scope=scope)


def base(**over):
    return replace(AssistantDefinition(
        slug="is", name="İş", model="medium", system_prompt="Sen analistsin.",
        tools=("search_documents", "calculate"), mcp=("jira",), mcp_write=True, code_exec=True, browser=True,
        planning=True, task_memory=True, subtasks=True), **over)


def test_scope_only_narrows_and_write_needs_explicit_scope():
    empty = narrowed(base(), skill(scope=()))
    assert empty.tools == ("search_documents",) and empty.mcp == ("jira",) and not empty.mcp_write
    assert not empty.code_exec and empty.browser
    writes = narrowed(base(), skill())
    assert writes.tools == () and writes.mcp == ("jira",) and writes.mcp_write and not writes.browser
    code = narrowed(base(), skill(scope=("code",)))
    assert code.tools == ("calculate",) and code.code_exec and code.mcp == ()
    # skill araç vermez: asistanda olmayan yetki kapsamla açılmaz
    assert not narrowed(base(mcp_write=False, code_exec=False, browser=False),
                        skill(scope=("code", "connections_write", "browser"))).code_exec
    assert not narrowed(base(mcp_write=False), skill()).mcp_write


def test_narrowed_has_no_plan_memory_or_nested_subtask_and_carries_method():
    n = narrowed(base(), skill())
    assert not (n.planning or n.task_memory or n.subtasks or n.delegates)
    assert "YÖNTEM METNİ" in n.system_prompt and "Alt görev" in n.system_prompt


def test_output_is_typed_and_falls_back_to_text():
    from modules.harness.domain.agent import AgentResult
    typed = AgentResult(answer="x", structured=SubTaskResult(summary="özet", findings=["120"], status="partial"))
    assert json.loads(output_text(typed, 500))["findings"] == ["120"]
    assert json.loads(output_text(AgentResult(answer="düz metin"), 500)) == {
        "summary": "düz metin", "findings": [], "files": [], "status": "done"}


def _runner(model, definition, skills=(), limits=None):
    return AgentRunner(model, limits or Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                       Store(StoredAssistant("jira-asistani", "Jira", definition, ())), {k.slug: k for k in skills},
                       Dir(), Client(), pending=Pending(), checkpoints=checkpoints_of(SAVER), model_context=lambda role: 16384)


def _names(call):
    return {t["function"]["name"] for t in call[1].get("tools") or []}


ORCH = replace(WRITE_DEF, subtasks=True, skills=("kayit",))
RESULT = {"summary": "Kayıt önerildi", "findings": ["SCRUM"], "files": [], "status": "done"}


async def test_orchestrator_root_has_write_tool_and_subtask_keeps_scope():
    """KY (ADR-083 eki): kök bağlı sistem yazma aracını kanal izniyle alır; alt görevin kapsamı ve temiz bağlamı aynı."""
    model = ScriptedModel(tool_call("sub_task", {"skill": "kayit", "task": "SCRUM'a kayıt aç", "expected_output": "kod"}),
                          tool_call("SubTaskResult", RESULT), answer("Bitti."))
    out = await _runner(model, ORCH, (skill(),)).handle(PORTAL, ask(), run_id=uuid.uuid4())
    root, child = model.calls[0], model.calls[1]
    assert {"sub_task", "jira__createJiraIssue"} <= _names(root)
    assert "jira__createJiraIssue" in _names(child) and "sub_task" not in _names(child)
    users = [m for m in child[1]["messages"] if m["role"] == "user"]
    assert len(users) == 1 and "SCRUM'a kayıt aç" in users[0]["content"]       # temiz bağlam
    step = out.body["metadata"]["steps"][0]
    assert step["tool"] == "sub_task:kayit" and step["ok"]
    assert "Kayıt önerildi" in step["output"] and step["duration_ms"] >= 0      # adım ayrıntısı (portal)
    tool_reply = [m for m in model.calls[2][1]["messages"] if m["role"] == "tool"][-1]["content"]
    assert "Kayıt önerildi" in tool_reply and "SCRUM" in tool_reply
    assert out.body["usage"]["total_tokens"] == 2 * 15 + 1 * 15       # kökün 2 turu + alt görevin 1 turu, bir kez


async def test_read_skill_cannot_write_and_general_gets_read_tools():
    model = ScriptedModel(tool_call("sub_task", {"skill": "general", "task": "Oku"}),
                          tool_call("SubTaskResult", RESULT), answer("Bitti."))
    await _runner(model, ORCH, (skill(),)).handle(PORTAL, ask(), run_id=uuid.uuid4())
    assert "jira__createJiraIssue" not in _names(model.calls[1])


async def test_write_in_subtask_stops_at_root_card_and_approval_resumes():
    model = ScriptedModel(tool_call("sub_task", {"skill": "kayit", "task": "Aç"}), tool_call("jira__createJiraIssue", ARGS))
    pending = Pending()
    runner = AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                         Store(StoredAssistant("jira-asistani", "Jira", ORCH, ())), {"kayit": skill()}, Dir(), Client(),
                         pending=pending, checkpoints=checkpoints_of(SAVER), model_context=lambda role: 16384)
    out = await runner.handle(PORTAL, ask(), run_id=uuid.uuid4())
    action = out.body["metadata"]["pending_action"]
    assert action["tool"] == "createJiraIssue"
    assert out.body["metadata"]["steps"][0]["tool"] == "sub_task:kayit"
    assert out.body["usage"]["total_tokens"] == 1 * 15 + 1 * 15       # onay yolu: kökün 1 turu + alt görevin 1 turu


async def test_tenant_limit_refuses_new_subtask_and_zero_means_unlimited():
    model = ScriptedModel(tool_call("sub_task", {"skill": "general", "task": "Oku"}), tool_call("SubTaskResult", RESULT),
                          tool_call("sub_task", {"skill": "general", "task": "Yine"}), answer("Bitti."))
    limits = Limits(mcp_action_ttl_s=900, subtasks_per_run=1)
    out = await _runner(model, ORCH, (skill(),), limits).handle(PORTAL, ask(), run_id=uuid.uuid4())
    steps = out.body["metadata"]["steps"]
    assert [s["ok"] for s in steps if s["tool"] == "sub_task:general"] == [True, False]


async def test_run_call_budget_is_shared_with_subtasks():
    """Çağrı sınırı koşunun toplamıdır: alt görev hakkı doldurunca yeni alt görev reddedilir, model cevap verir."""
    model = ScriptedModel(tool_call("sub_task", {"skill": "general", "task": "Oku"}),
                          tool_call("jira__searchJiraIssuesUsingJql", {"jql": "x"}), tool_call("SubTaskResult", RESULT),
                          tool_call("sub_task", {"skill": "general", "task": "Yine"}), answer("Bitti."))
    limits = Limits(mcp_action_ttl_s=900, agent_tool_calls_per_run=2)
    out = await _runner(model, ORCH, (skill(),), limits).handle(PORTAL, ask(), run_id=uuid.uuid4())
    steps = out.body["metadata"]["steps"]
    assert [s["ok"] for s in steps if s["tool"] == "sub_task:general"] == [True, False]
    assert out.body["choices"][0]["message"]["content"] == "Bitti."


async def test_subtask_request_never_carries_tool_choice():
    """Çerçeve tipli sonuç için `tool_choice` verir; model geçidi reddediyor (ölçüm 2026-10-31): gövdeye gitmez."""
    model = ScriptedModel(tool_call("sub_task", {"skill": "general", "task": "Oku"}), tool_call("SubTaskResult", RESULT),
                          answer("Bitti."))
    await _runner(model, ORCH, (skill(),)).handle(PORTAL, ask(), run_id=uuid.uuid4())
    assert len(model.calls) == 3 and all("tool_choice" not in b for _, b in model.calls)


async def test_setting_off_changes_nothing():
    plain = Definition("medium", "Sen analistsin.", (), 0.1)
    assert "subtasks" not in plain.to_dict() and "plan_approval" not in plain.to_dict()
    model = ScriptedModel(answer("Merhaba."))
    await _runner(model, plain).handle(PORTAL, ask("Merhaba"))
    assert "sub_task" not in _names(model.calls[0])


async def test_approval_resumes_inside_subtask_and_write_runs_once():
    client = Client()
    model = ScriptedModel(tool_call("sub_task", {"skill": "kayit", "task": "Aç"}), tool_call("jira__createJiraIssue", ARGS),
                          tool_call("SubTaskResult", RESULT), answer("Kayıt açıldı."))
    runner = AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                         Store(StoredAssistant("jira-asistani", "Jira", ORCH, ())), {"kayit": skill()}, Dir(), client,
                         pending=Pending(), checkpoints=checkpoints_of(SAVER), model_context=lambda role: 16384)
    first = await runner.handle(PORTAL, ask(), run_id=uuid.uuid4())
    action = first.body["metadata"]["pending_action"]["id"]
    assert client.calls == []
    second = await runner.handle(PORTAL, ask("Onaylıyorum", hisar_action={"id": action, "decision": "approve"}))
    assert second.body["metadata"]["action"] == {"id": action, "status": "approved"}
    assert client.calls == [("sk-chat", "hx_jira-createJiraIssue", ARGS)]             # tam bir kez
    assert second.body["choices"][0]["message"]["content"] == "Kayıt açıldı."


async def test_first_plan_goes_to_approval_card_then_updates_do_not():
    todos = [{"content": "Oku", "status": "pending"}]
    definition = Definition("medium", "Sen analistsin.", (), 0.1, planning=True, plan_approval=True)
    model = ScriptedModel(tool_call("write_todos", {"todos": todos}, cid="p1"),
                          tool_call("write_todos", {"todos": [{"content": "Oku", "status": "completed"}]}, cid="p2"),
                          answer("Bitti."))
    runner = _runner(model, definition)
    first = await runner.handle(PORTAL, ask("Bülteni incele"))
    card = first.body["metadata"]["pending_action"]
    assert (card["connection"], card["tool"]) == ("Plan", "write_todos") and card["arguments"]["todos"] == todos
    done = await runner.handle(PORTAL, ask("Onay", hisar_action={"id": card["id"], "decision": "approve"}))
    assert "pending_action" not in done.body["metadata"]                            # güncelleme sorulmaz
    assert done.body["choices"][0]["message"]["content"] == "Bitti."


async def test_live_steps_read_running_subtask_from_real_checkpoints():
    """GK: alt görev onayda dururken kök ve iç içe grafiğin gerçek checkpoint'inden adımlar okunur."""
    from langgraph.checkpoint.memory import InMemorySaver

    from modules.harness.services.task_transcript import live_steps
    saver, pending = InMemorySaver(), Pending()
    model = ScriptedModel(tool_call("sub_task", {"skill": "kayit", "task": "Aç"}, cid="s1"),
                          tool_call("jira__searchJiraIssuesUsingJql", {"jql": "x"}, cid="r1"),
                          tool_call("jira__createJiraIssue", ARGS, cid="w1"))
    runner = AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(),
                         Store(StoredAssistant("jira-asistani", "Jira", ORCH, ())), {"kayit": skill()}, Dir(), Client(),
                         pending=pending, checkpoints=checkpoints_of(saver), model_context=lambda role: 16384)
    await runner.handle(PORTAL, ask())
    (row,) = pending.rows.values()
    steps = await live_steps(saver, row[2].thread_id)
    assert [s["tool"] for s in steps] == ["sub_task:kayit"] and steps[0]["running"] is True
    assert steps[0]["steps"][0]["tool"] == "mcp:Atlassian Cloud/searchJiraIssuesUsingJql"


READ = tool_call("jira__searchJiraIssuesUsingJql", {"jql": "x"}, cid="r1")
AGAIN = tool_call("sub_task", {"skill": "general", "task": "Yine"}, cid="t2")


async def _cut_short(model):
    """Kök: alt görev (bir okuma turu harcar, sonra düşer) → ikinci alt görev (bütçe 40) → cevap."""
    limits = Limits(mcp_action_ttl_s=900, delegate_timeout_s=1, run_token_budget=40)
    return (await _runner(model, ORCH, (skill(),), limits).handle(PORTAL, ask(), run_id=uuid.uuid4())).body


def _assert_absorbed(body, model, error, child_tokens):
    """Kök kullanımı alt koşunun biriken jetonunu içerir; adımın alt adımları dolu; sonraki alt görev bütçeyi görür."""
    first, second = body["metadata"]["steps"]
    assert first["tool"] == "sub_task:general" and not first["ok"] and first["error"] == error
    assert [s["tool"] for s in first["steps"]] == ["mcp:Atlassian Cloud/searchJiraIssuesUsingJql"]
    assert second["tool"] == "sub_task:general" and not second["ok"]
    replies = [m["content"] for m in model.calls[-1][1]["messages"] if m["role"] == "tool"]
    assert "jeton bütçesi doldu" in replies[-1]
    assert body["usage"]["total_tokens"] == 3 * 15 + child_tokens         # kökün üç turu + alt koşu
    return replies


async def test_subtask_timeout_keeps_usage_steps_and_budget():
    model = StallingModel(tool_call("sub_task", {"skill": "general", "task": "Oku"}), READ, AGAIN, answer("Bitmedi."),
                          stall=2)
    replies = _assert_absorbed(await _cut_short(model), model, "timeout", 15)
    assert "zamanında bitmedi" in replies[0]                              # modelin gördüğü metin aynen


async def test_subtask_error_after_spending_keeps_usage_steps_and_budget():
    model = ScriptedModel(tool_call("sub_task", {"skill": "general", "task": "Oku"}), READ, answer(""), AGAIN,
                          answer("Bitmedi."))
    replies = _assert_absorbed(await _cut_short(model), model, "failed", 30)     # boş cevap: EmptyAnswerError
    assert "Araç başarısız: Asistan şu an cevap üretemedi" in replies[0]


async def test_record_mode_returns_subtask_live_reads():
    """Kayıt kipi (ADR-047): alt görevin canlı okuması dışarı dönen kayıtlı yanıtlarda."""
    store = VersionedStore({("jira-asistani", "draft"): StoredAssistant("jira-asistani", "Jira", ORCH, ())})
    model = ScriptedModel(tool_call("sub_task", {"skill": "general", "task": "Oku"}), READ,
                          tool_call("SubTaskResult", RESULT), answer("Bitti."))
    runner = AgentRunner(model, Limits(mcp_action_ttl_s=900), Search(), Library(), ConcurrencyGate(), store,
                         {"kayit": skill()}, Dir(), Client(), pending=Pending(), checkpoints=checkpoints_of(SAVER),
                         model_context=lambda role: 16384)
    out = await runner.handle(PORTAL, eval_ask("Kaç kayıt?", hisar_channel="eval", hisar_record=True))
    (rec,) = out.body["metadata"]["recorded"]
    assert rec["tool"] == "searchJiraIssuesUsingJql" and rec["response"] == "SCRUM-12 oluşturuldu"


def _spy_executed(monkeypatch):
    """Kökün ara katmanının gördüğü iletiler (`executed_write` olduğu gibi çalışır, yalnızca girdisi kaydedilir)."""
    from modules.harness.services import harness

    seen: list[list] = []

    def spy(messages):
        seen.append(list(messages))
        return original(messages)
    original = harness.executed_write
    monkeypatch.setattr(harness, "executed_write", spy)
    return seen


async def _subtask_decided(decision, *after):
    model = ScriptedModel(tool_call("sub_task", {"skill": "kayit", "task": "Aç"}), tool_call("jira__createJiraIssue", ARGS),
                          *after)
    runner = _runner(model, ORCH, (skill(),))
    first = await runner.handle(PORTAL, ask(), run_id=uuid.uuid4())
    action = first.body["metadata"]["pending_action"]["id"]
    return await runner.handle(PORTAL, ask("Karar", hisar_action={"id": action, "decision": decision}))


async def test_root_summary_after_executed_write_in_subtask_is_kept(monkeypatch):
    """YI K6: alt görevde onaylı yürütme köke taşınır; kökün `sub_task` iletisi işaretli, "Kaydı açtım" iddia değil."""
    from modules.harness.services.answer_checks import EXECUTED_WRITE

    seen = _spy_executed(monkeypatch)
    done = await _subtask_decided("approve", tool_call("SubTaskResult", RESULT), answer("Kaydı açtım."))
    assert done.body["choices"][0]["message"]["content"] == "Kaydı açtım."
    assert "problems" not in done.body["metadata"]["context"]
    marked = [m for m in seen[-1] if getattr(m, "name", None) == "sub_task"]
    assert marked and marked[-1].additional_kwargs == {EXECUTED_WRITE: True}


async def test_root_summary_after_executed_write_and_subtask_error_is_kept():
    """Denetmen önerisi 3: alt görev yazmayı yürütüp sonra hatayla biterse de kökün iletisi işaretli."""
    done = await _subtask_decided("approve", answer(""), answer("Kaydı açtım."))
    assert done.body["metadata"]["steps"][-1]["error"] == "failed"
    assert done.body["choices"][0]["message"]["content"] == "Kaydı açtım."


async def test_root_write_claim_after_rejected_subtask_write_is_replaced():
    from modules.harness.services.answer_checks import WRITE_NOT_DONE

    done = await _subtask_decided("reject", tool_call("SubTaskResult", RESULT | {"summary": "Açılmadı"}),
                                  answer("Talebi oluşturdum."))
    assert done.body["choices"][0]["message"]["content"] == WRITE_NOT_DONE
