"""Koşu kaydındaki araç adları (KAY): modelin uydurduğu ad aynen yazılmaz; mühürlü ajanda plan ve bellek onayı kendi
adıyla, bağlı sistem aracınınki gizli."""
from dataclasses import replace

from modules.harness.domain.agent import UNDEFINED_TOOL
from tests.modules.harness import test_mcp_write as mcp
from tests.modules.harness import test_plan as plans
from tests.modules.harness import test_web_search as web
from tests.modules.harness.test_agent_runner import ScriptedModel, answer, tool_call
from tests.modules.harness.test_mcp_write import ARGS, PORTAL, Pending
from tests.modules.harness.test_run_trace import calls, logged, timeline
from tests.modules.harness.test_subtask import ORCH, RESULT

MADE_UP = "ahmet_yilmaz_10000000146"


def seal(runner):
    """Çözülen asistan mühürlü, araç adları gizli."""
    resolve = runner._resolver.resolve

    async def sealed(*args, **kw):
        assistant, caller, collections = await resolve(*args, **kw)
        return replace(assistant, sealed=True, hide_tools=True), caller, collections

    runner._resolver.resolve = sealed
    return runner


async def test_made_up_tool_name_is_not_written_but_the_chat_keeps_it():
    model = ScriptedModel(tool_call(MADE_UP, {}, "x"),
                          tool_call("sub_task", {"skill": "general", "task": "Oku"}, "c1"),
                          tool_call(MADE_UP, {}, "w1"), tool_call("SubTaskResult", RESULT, "sr"), answer("Bitti."))
    runner = mcp.runner(model, ORCH)
    log = logged(runner)
    out = await runner.handle(PORTAL, mcp.ask())
    first, sub = timeline(log)
    assert (first["id"], first["tool"], sub["steps"][0]["tool"]) == ("x", UNDEFINED_TOOL, UNDEFINED_TOOL)
    record = log.records[-1][1]
    assert record.tool_calls[0].tool == UNDEFINED_TOOL and MADE_UP not in str(record)
    assert out.body["metadata"]["steps"][0]["tool"] == MADE_UP


async def test_refused_made_up_name_is_not_written():
    many = calls(*((f"c{i}", MADE_UP, {}) for i in range(3)))
    runner = web.runner(ScriptedModel(many, answer("2")), None, replace(web.WEB_DEF, tools=("calculate",)),
                        lim=web.limits(agent_tool_calls_per_run=1))
    log = logged(runner)
    await runner.handle(PORTAL, web.ask())
    assert timeline(log, "limit") == [{"k": "limit", "tool": UNDEFINED_TOOL, "count": 2}]


async def test_sealed_agent_names_the_plan_approval_and_hides_the_tool_one():
    model = plans.Model(plans.plan(*plans.FLOW_PLAN), plans.done(), plans.review(), plans.done(), answer("Bitti."))
    runner = seal(plans.build(model, plans.APPROVAL_DEF))
    log = logged(runner)
    out = await runner.handle(PORTAL, mcp.ask("Rapor"))
    action = out.body["metadata"]["pending_action"]["id"]
    await runner.handle(PORTAL, mcp.ask(hisar_action={"id": action, "decision": "approve"}))
    assert [e["tool"] for e in timeline(log, "approval")] == ["mcp:Plan/write_todos"]

    runner = seal(mcp.runner(ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Tamam.")),
                             pending=Pending()))
    log = logged(runner)
    out = await runner.handle(PORTAL, mcp.ask())
    action = out.body["metadata"]["pending_action"]["id"]
    await runner.handle(PORTAL, mcp.ask(hisar_action={"id": action, "decision": "approve"}))
    assert [e["tool"] for e in timeline(log, "approval")] == ["mcp"]
