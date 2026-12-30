"""Koşu izi gerçek ajan döngüsünde (KAY): iç adımlar ve kimlikler, onay, sınıra takılan çağrı, durdurulan ve hata veren
koşu, doküman başlıkları, aramadan gelen sayfa, dosyalar."""
import asyncio
import json
import uuid
from dataclasses import replace

import pytest

from hisar_core.errors import AppError, Shared
from hisar_core.limits import Limit
from modules.harness.domain.web_search import WebResult
from modules.harness.ports import SearchHit, StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.call_trail import FROM_SEARCH
from modules.studio.contract import Definition, Delegate, RetrievalMode
from tests.contracts.sandbox.fakes import FakeSandboxes
from tests.modules.harness import test_browser_tools as browser
from tests.modules.harness import test_mcp_write as mcp
from tests.modules.harness import test_plan as plans
from tests.modules.harness import test_presentation_tool as decks
from tests.modules.harness import test_web_search as web
from tests.modules.harness.test_agent_runner import (
    COL,
    DOC,
    FakeFiles,
    Library,
    Limits,
    RunLog,
    ScriptedModel,
    Search,
    Store,
    answer,
    code_runner,
    code_sandbox,
    outage,
    tool_call,
)
from tests.modules.harness.test_mcp_write import API, ARGS, PORTAL, Client, Pending
from tests.modules.harness.test_subtask import ORCH, RESULT

STEP = "mcp:Atlassian Cloud/createJiraIssue"


def calls(*items):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
        for cid, name, args in items]}


def logged(runner):
    log = runner._run_log = RunLog()
    return log


def timeline(log, kind="tool", at=-1):
    return [e for e in log.records[at][1].timeline if e["k"] == kind]


async def stop(runner, body, reached: asyncio.Event, log):
    """Akışı başlatır, `reached` olunca istemci kopar; koşunun kaydı."""
    out = await runner.handle(PORTAL, {**body, "stream": True})
    chunks = out.chunks

    async def read():
        async for _ in chunks:
            pass
    reading = asyncio.create_task(read())
    await asyncio.wait_for(reached.wait(), 5)
    reading.cancel()
    await asyncio.gather(reading, return_exceptions=True)
    await chunks.aclose()
    for _ in range(200):
        if log.records:
            break
        await asyncio.sleep(0.01)
    return log.records[-1][1]


async def test_sub_task_inner_steps_carry_chained_ids_and_durations():
    model = ScriptedModel(tool_call("sub_task", {"skill": "general", "task": "Oku"}, "c1"),
                          tool_call("jira__searchJiraIssuesUsingJql", {"jql": "GİZLİ"}, "w1"),
                          tool_call("SubTaskResult", RESULT, "sr"), answer("Bitti."))
    runner = mcp.runner(model, ORCH)
    log = logged(runner)
    out = await runner.handle(PORTAL, mcp.ask())
    (event,) = timeline(log)
    assert (event["id"], event["tool"], event["ok"]) == ("c1", "sub_task:general", True)
    print("OLAY", event)
    (inner,) = event["steps"]
    assert (inner["id"], inner["tool"], inner["ok"]) == ("c1/w1", "mcp:Atlassian Cloud/searchJiraIssuesUsingJql", True)
    assert inner["ms"] >= 0 and "GİZLİ" not in str(log.records[-1][1].timeline)
    assert not {"call_id", "ms", "id"} & set(out.body["metadata"]["steps"][0]["steps"][0])     # dış biçim aynı


async def test_parallel_calls_are_traced_once_each():
    class Slow(Search):
        async def search(self, collection_ids, query, *args, **kw):
            await asyncio.sleep(0.05 if query == "yavaş" else 0)
            return await super().search(collection_ids, query, *args, **kw)

    model = ScriptedModel(calls(("a", "search_documents", {"query": "yavaş"}), ("b", "search_documents", {"query": "x"})),
                          answer("Bitti [1]."))
    runner = web.runner(model, None, Definition("medium", "Sen İK asistanısın.", ("search_documents",), 0.1,
                                                retrieval_mode=RetrievalMode.AUTO), search=Slow())
    log = logged(runner)
    await runner.handle(PORTAL, web.ask())
    assert sorted(e["id"] for e in timeline(log)) == ["a", "b"]


@pytest.mark.parametrize(("decision", "kind"), [("approve", "approve"), ("reject", "reject")])
async def test_decision_is_an_event_of_the_resumed_run(decision, kind):
    pending = Pending()
    runner = mcp.runner(ScriptedModel(tool_call("jira__createJiraIssue", ARGS), answer("Tamam.")), pending=pending)
    log = logged(runner)
    out = await runner.handle(PORTAL, mcp.ask())
    action = out.body["metadata"]["pending_action"]["id"]
    assert timeline(log, "approval") == [] and timeline(log)[0]["pending"]
    await runner.handle(PORTAL, mcp.ask(hisar_action={"id": action, "decision": decision}))
    assert timeline(log, "approval") == [{"k": "approval", "action_id": action, "tool": STEP, "decision": kind}]
    assert "SCRUM" not in str(log.records[-1][1].timeline)


async def test_decision_inside_a_sub_task_reaches_the_root_once():
    model = ScriptedModel(tool_call("sub_task", {"skill": "general", "task": "Aç"}, "c1"),
                          tool_call("jira__createJiraIssue", ARGS, "w1"), tool_call("SubTaskResult", RESULT, "sr"),
                          answer("Bitti."))
    from tests.modules.harness.test_subtask import _runner, skill
    runner = _runner(model, ORCH, (skill(),))
    model.script[0] = tool_call("sub_task", {"skill": "kayit", "task": "Aç"}, "c1")
    log = logged(runner)
    out = await runner.handle(PORTAL, mcp.ask())
    action = out.body["metadata"]["pending_action"]["id"]
    assert timeline(log)[0]["steps"][0]["pending"]
    await runner.handle(PORTAL, mcp.ask(hisar_action={"id": action, "decision": "approve"}))
    assert [e["action_id"] for e in timeline(log, "approval")] == [action]
    (event,) = timeline(log)
    assert [(s["id"], s["ok"]) for s in event["steps"]] == [("c1/w1", True)]


async def test_refused_calls_are_counted_once_and_executed_ones_are_not():
    """Koşu sınırı ve araç başına sınır aynı çağrıyı reddeder: iki ileti, bir sayım."""
    many = calls(*((f"c{i}", "calculate", {"expression": "1+1"}) for i in range(4)))
    runner = web.runner(ScriptedModel(many, answer("2")), None, replace(web.WEB_DEF, tools=("calculate",)),
                        lim=web.limits(agent_tool_calls_per_run=2, agent_calls_per_tool=2))
    log = logged(runner)
    await runner.handle(PORTAL, web.ask())
    assert timeline(log, "limit") == [{"k": "limit", "tool": "calculate", "count": 2}]
    assert [e["id"] for e in timeline(log)] == ["c0", "c1"]


async def test_refused_calls_of_a_sub_task_reach_the_root_and_typed_output_is_not_one():
    """Alt görevin tipli çıktısı da araçlar koşmadan ileti alır; sınıra takılmış sayılmaz."""
    model = ScriptedModel(tool_call("sub_task", {"skill": "general", "task": "Oku"}, "c1"),
                          calls(*((f"w{i}", "jira__searchJiraIssuesUsingJql", {}) for i in range(3))),
                          tool_call("SubTaskResult", RESULT, "sr"), answer("Bitti."))
    runner = mcp.runner(model, ORCH)
    runner._limits.values[Limit.AGENT_CALLS_PER_TOOL] = 1
    log = logged(runner)
    await runner.handle(PORTAL, mcp.ask())
    assert timeline(log, "limit") == [
        {"k": "limit", "tool": "mcp:Atlassian Cloud/searchJiraIssuesUsingJql", "count": 2}]


async def test_refused_browser_step_is_an_event():
    pages = calls(*((f"p{i}", "browser_navigate", {"url": f"https://form.firma.com.tr/{i}"}) for i in range(3)))
    runner = browser.runner(ScriptedModel(pages, answer("Bitti.")), FakeSandboxes(), browser.Mcp())
    runner._limits.values[Limit.BROWSER_STEPS_PER_RUN] = 2
    log = logged(runner)
    await runner.handle(PORTAL, browser.form_ask())
    assert timeline(log, "limit") == [{"k": "limit", "tool": "mcp:Web tarayıcısı/browser_navigate", "count": 1}]


async def test_stopped_run_keeps_its_steps_and_the_running_sub_tasks():
    reached = asyncio.Event()

    class Stuck(ScriptedModel):
        async def stream_chat(self, caller, body):
            if len(self.calls) == 3:                    # alt görev ilk aracını bitirdi, ikinci turu bitmiyor
                reached.set()
                await asyncio.Event().wait()
            return await super().stream_chat(caller, body)

    model = Stuck(tool_call("jira__searchJiraIssuesUsingJql", {}, "c0"),
                  tool_call("sub_task", {"skill": "general", "task": "Oku"}, "c1"),
                  tool_call("jira__searchJiraIssuesUsingJql", {}, "w1"))
    runner = mcp.runner(model, ORCH)
    log = logged(runner)
    run = await stop(runner, mcp.ask(), reached, log)
    assert (run.outcome, run.finish, run.error_code) == ("cancelled", "cancelled", None)
    first, sub = timeline(log)
    assert first["id"] == "c0" and (sub["id"], sub["tool"], sub["ok"]) == ("c1", "sub_task:general", False)
    assert [(s["id"], s["ok"]) for s in sub["steps"]] == [("c1/w1", True)]
    assert run.turns == 2 and run.prompt_tokens > 0


async def test_stopped_delegate_shows_the_tool_it_was_running():
    reached = asyncio.Event()

    class Stuck(Client):
        async def call(self, caller, name, arguments, per_user=False):
            reached.set()
            await asyncio.Event().wait()

    root = Definition("medium", "Kök", (), 0.1, delegates=(Delegate("alt", "Jira sor"),))
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "alt", "question": "Kaç?"}, "c1"),
                          tool_call("jira__searchJiraIssuesUsingJql", {}, "w1"))
    store = Store(StoredAssistant("kok", "Kök", root, ()), StoredAssistant("alt", "Alt", mcp.WRITE_DEF, ()))
    runner = AgentRunner(model, Limits(delegates_per_assistant=3, mcp_action_ttl_s=900), Search(), Library(),
                         ConcurrencyGate(), store, {}, mcp.Dir(), Stuck(), model_context=lambda role: 16384)
    log = logged(runner)
    await stop(runner, mcp.ask() | {"model": "assistant:kok"}, reached, log)
    (sub,) = timeline(log)
    assert (sub["id"], sub["tool"], sub["ok"]) == ("c1", "assistant:alt", False)
    assert [(s["id"], s["tool"], s["ok"]) for s in sub["steps"]] == [
        ("c1/w1", "mcp:Atlassian Cloud/searchJiraIssuesUsingJql", False)]


class Hanging(Client):
    """Bağlı sistem hiç yanıt vermiyor."""
    async def call(self, caller, name, arguments, per_user=False):
        await asyncio.Event().wait()


READ_JIRA = "mcp:Atlassian Cloud/searchJiraIssuesUsingJql"


@pytest.mark.parametrize("kind", ["sub_task", "delegate"])
async def test_timed_out_sub_run_shows_the_tool_it_was_running_only_in_the_trace(kind):
    call, name = (tool_call("sub_task", {"skill": "general", "task": "Oku"}, "c1"), "sub_task:general") \
        if kind == "sub_task" else (tool_call("ask_assistant", {"assistant": "alt", "question": "Kaç?"}, "c1"),
                                    "assistant:alt")
    root = ORCH if kind == "sub_task" else Definition("medium", "Kök", (), 0.1, delegates=(Delegate("alt", "Sor"),))
    store = Store(StoredAssistant("kok", "Kök", root, ()), StoredAssistant("alt", "Alt", mcp.WRITE_DEF, ()))
    runner = AgentRunner(ScriptedModel(call, tool_call("jira__searchJiraIssuesUsingJql", {}, "w1"), answer("Olmadı.")),
                         Limits(delegates_per_assistant=3, mcp_action_ttl_s=900, delegate_timeout_s=1), Search(),
                         Library(), ConcurrencyGate(), store, {}, mcp.Dir(), Hanging(),
                         model_context=lambda role: 16384)
    log = logged(runner)
    out = await runner.handle(PORTAL, mcp.ask() | {"model": "assistant:kok"})
    (event,) = timeline(log)
    assert (event["id"], event["tool"], event["error"]) == ("c1", name, "timeout")
    assert [(s["id"], s["tool"], s["ok"]) for s in event["steps"]] == [("c1/w1", READ_JIRA, False)]
    (step,) = out.body["metadata"]["steps"]                                  # dış yanıt aynı
    assert step["tool"] == name and not step.get("steps")


async def test_tool_cut_two_levels_down_reaches_the_root_trace():
    """Alt asistanın alt asistanı zaman aşımına uğradı, alt asistan bitti: kesilen araç kökte de yerinde."""
    def asks(slug):
        return Definition("medium", "Sor", (), 0.1, delegates=(Delegate(slug, "Sor"),))

    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "orta", "question": "Kaç?"}, "c1"),
                          tool_call("ask_assistant", {"assistant": "alt", "question": "Kaç?"}, "s1"),
                          tool_call("jira__searchJiraIssuesUsingJql", {}, "w1"), answer("Okuyamadım."),
                          answer("Olmadı."))

    class Bounded(Limits):
        async def get(self, tenant_id, limit):
            if limit == Limit.DELEGATE_TIMEOUT_S and len(model.calls) == 2:
                return 1                                                     # yalnız en içteki kısa
            return await super().get(tenant_id, limit)

    store = Store(StoredAssistant("kok", "Kök", asks("orta"), ()), StoredAssistant("orta", "Orta", asks("alt"), ()),
                  StoredAssistant("alt", "Alt", mcp.WRITE_DEF, ()))
    runner = AgentRunner(model, Bounded(delegates_per_assistant=3, mcp_action_ttl_s=900), Search(), Library(),
                         ConcurrencyGate(), store, {}, mcp.Dir(), Hanging(), model_context=lambda role: 16384)
    log = logged(runner)
    await runner.handle(PORTAL, mcp.ask() | {"model": "assistant:kok"})
    (event,) = timeline(log)
    (inner,) = event["steps"]
    assert (event["ok"], inner["id"], inner["error"]) == (True, "c1/s1", "timeout")
    assert [(s["id"], s["tool"]) for s in inner["steps"]] == [("c1/s1/w1", READ_JIRA)]


async def test_failed_run_keeps_its_steps():
    model = ScriptedModel(tool_call("jira__searchJiraIssuesUsingJql", {}, "c0"), outage(Shared.MODEL_TIMEOUT))
    runner = mcp.runner(model)
    log = logged(runner)
    with pytest.raises(AppError):
        await runner.handle(PORTAL, mcp.ask())
    run = log.records[-1][1]
    assert (run.outcome, run.finish, run.error_code) == ("error", "error", "model_timeout")
    assert [e["id"] for e in timeline(log)] == ["c0"] and [c.tool for c in run.tool_calls]


@pytest.mark.parametrize("retrieval", [RetrievalMode.AUTO, RetrievalMode.ALWAYS])
async def test_document_titles_only_in_the_portal(retrieval):
    """Arama, okuma ve ön arama: dosya adı ve başlık yalnız portal cevabında ve akışında; API yanıtı aynı."""
    class Hits(Search):
        async def search(self, *args, **kw):
            return [SearchHit("metin", DOC, "izin.md", ("Madde 2",), 3, 3, 0.03)] * 2

    definition = Definition("medium", "Sen İK asistanısın.", ("search_documents", "get_document"), 0.1,
                            retrieval_mode=retrieval)
    store = Store(StoredAssistant(web.SLUG, "İK", definition, (COL,)))
    for caller in (PORTAL, API):
        model = ScriptedModel(calls(("a", "search_documents", {"query": "izin"}),
                                    ("b", "get_document", {"document_id": str(DOC)})), answer("On dört gün [1]."))
        runner = web.runner(model, None, store=store, search=Hits())
        log = logged(runner)
        out = await runner.handle(caller, web.ask() | {"stream": True}, protocol="agent")
        raw = b"".join([c async for c in out.chunks]).decode()
        steps = 3 if retrieval == RetrievalMode.ALWAYS else 2       # ön arama
        shown = raw.count('"found_titles": ["izin.md › Madde 2"]')
        assert shown == (2 * steps if caller is PORTAL else 0)      # canlı adımda ve yetkili cevapta
        assert "found_titles" not in raw or caller is PORTAL
        assert "izin.md" not in str(log.records[-1][1].timeline)


async def test_sub_task_document_titles_reach_the_nested_step():
    definition = Definition("medium", "Sen İK asistanısın.", ("search_documents",), 0.1, subtasks=True,
                            retrieval_mode=RetrievalMode.AUTO)
    store = Store(StoredAssistant(web.SLUG, "İK", definition, (COL,)))
    for caller in (PORTAL, API):
        model = ScriptedModel(tool_call("sub_task", {"skill": "general", "task": "Oku"}, "c1"),
                              tool_call("search_documents", {"query": "izin"}, "w1"),
                              tool_call("SubTaskResult", RESULT, "sr"), answer("Bitti."))
        out = await web.runner(model, None, store=store).handle(caller, web.ask())
        inner = out.body["metadata"]["steps"][0]["steps"][0]
        assert inner.get("found_titles") == (["izin.md › Madde 2"] if caller is PORTAL else None)


async def test_page_opened_from_the_web_results_is_not_written():
    """Adres web sonucuyla birebir aynıysa yazılmaz, model değiştirdiyse yazılır; API yanıtı değişmez."""
    found, changed = "https://form.firma.com.tr/sonuc", "https://form.firma.com.tr/sonuc?x=1"
    for caller in (PORTAL, API):
        model = ScriptedModel(tool_call("web_search", {"query": "form"}, "s"),
                              calls(("a", "browser_navigate", {"url": found}),
                                    ("b", "browser_navigate", {"url": changed})), answer("Bitti."))
        client = browser.Mcp()
        runner = browser.runner(model, FakeSandboxes(), client, definition=replace(browser.WEB_DEF,
                                                                                   tools=("web_search",)))
        runner._engine._prepare._setup._web_search = web.ports(web.Web([WebResult("Form", found, "özet")]))
        runner._limits.values |= {Limit.WEB_SEARCH_ALLOWED: 1, Limit.WEB_SEARCHES_PER_MONTH: 10}
        out = await runner.handle(caller, browser.form_ask())
        shown = [s["arguments"]["url"] for s in out.body["metadata"]["steps"][1:]]
        assert shown == [FROM_SEARCH if caller is PORTAL else found, changed]
        assert [c[2]["url"] for c in client.calls] == [found, changed]           # açılan adres aynı


async def test_plan_steps_have_their_own_ids_and_inner_steps():
    model = plans.Model(plans.PLAN_CALL, plans.plan(plans.step("Oku"), plans.step("Yaz")),
                        tool_call("jira__searchJiraIssuesUsingJql", {}, "w1"), plans.done(), plans.review(),
                        tool_call("jira__searchJiraIssuesUsingJql", {}, "w1"), plans.done(), answer("Bitti."))
    runner = plans.build(model)
    log = logged(runner)
    await runner.handle(PORTAL, mcp.ask("Rapor"), run_id=uuid.uuid4())
    events = timeline(log)
    steps = [e for e in events if e["tool"].startswith("sub_task:")]
    assert len(events) == 3 and len({e["id"] for e in events}) == 3
    assert [s["id"] for e in steps for s in e["steps"]] == [f"{e['id']}/w1" for e in steps]


async def test_stopped_plan_keeps_the_finished_and_the_running_step():
    reached = asyncio.Event()

    class Stuck(plans.Model):
        async def stream_chat(self, caller, body):
            if len(self.script) == 0:
                reached.set()
                await asyncio.Event().wait()
            return await super().stream_chat(caller, body)

        async def complete(self, caller, body):
            if len(self.script) == 0:
                reached.set()
                await asyncio.Event().wait()
            return await super().complete(caller, body)

    model = Stuck(plans.PLAN_CALL, plans.plan(plans.step("Oku"), plans.step("Yaz")), plans.done(), plans.review(),
                  tool_call("jira__searchJiraIssuesUsingJql", {}, "w1"))
    runner = plans.build(model)
    log = logged(runner)
    await stop(runner, mcp.ask("Rapor"), reached, log)
    _, first, second = timeline(log)
    assert first["ok"] and not second["ok"] and first["id"] != second["id"]
    assert [s["id"] for s in second["steps"]] == [f"{second['id']}/w1"]


async def test_files_are_summed_on_the_event_that_made_them():
    """Sunum kendi çağrısında, kodun dosyaları koşu kapanırken teslim edilir; ad yazılmaz."""
    model = ScriptedModel(tool_call(decks.CREATE_PRESENTATION, decks.VALID, "p"), answer("Hazır."))
    runner = decks.runner(model, decks.ports())
    log = logged(runner)
    await runner.handle(PORTAL, decks.ask())
    (event,) = timeline(log)
    assert (event["id"], event["file_count"], event["file_types"], event["file_bytes"]) == ("p", 1, ["pptx"], 8)
    assert "Sunum.pptx" not in str(event)
    model = ScriptedModel(tool_call("run_code", {"code": "print(42)", "language": "python"}, "k"), answer("Hazır."))
    runner = code_runner(model, code_sandbox(), FakeFiles())
    log = logged(runner)
    out = await runner.handle(PORTAL, mcp.ask() | {"model": "assistant:veri"})
    (event,) = timeline(log)
    files = out.body["metadata"]["files"]
    assert files and (event["language"], event["file_count"]) == ("python", len(files))
    assert event["file_bytes"] == sum(f["size"] for f in files) and "print" not in str(event)
