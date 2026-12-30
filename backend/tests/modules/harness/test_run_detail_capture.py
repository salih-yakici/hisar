"""Koşu ayrıntısının yakalanması (KAY K4–K8, K11): hangi adımdan ne yazılır, mühürlü ajan, web sonucu, kurtarılan koşu;
ayrıntı cevaba, akışa, koşu özetine ve thread dökümüne girmez."""
import asyncio
import json
import uuid
from dataclasses import replace

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from hisar_core.log import is_secret_name
from modules.harness.contract import Channel
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.run_detail import RunDetailLog
from modules.harness.ports import StoredAssistant
from modules.harness.services.call_trail import FROM_SEARCH, RunTrail
from modules.harness.services.code_session import drain
from modules.harness.services.detail_capture import detail_share, restore_details
from modules.harness.services.run_detail import RunDetailRecorder
from modules.studio.contract import Definition, RetrievalMode
from tests.agent_service.fakes import checkpoints_of
from tests.contracts.sandbox.fakes import FakeSandboxes
from tests.modules.harness import test_browser_tools as browsing
from tests.modules.harness import test_delegate_chain as chain
from tests.modules.harness import test_mcp_write as mcp
from tests.modules.harness import test_plan as plans
from tests.modules.harness import test_web_search as web
from tests.modules.harness.run_detail_kit import DETAIL, TCKN, Details, Masker, inputs, recording, steps
from tests.modules.harness.test_agent_eval import VersionedStore
from tests.modules.harness.test_agent_runner import (
    COL,
    PORTAL_USER,
    FakeFiles,
    Limits,
    ScriptedModel,
    Store,
    answer,
    body,
    code_runner,
    code_sandbox,
    tool_call,
)
from tests.modules.harness.test_mcp_write import API, PORTAL, Pending
from tests.modules.harness.test_run_trace import calls, timeline
from tests.modules.harness.test_run_trace_names import MADE_UP, seal
from tests.modules.harness.test_subtask import ORCH, RESULT

READ = "jira__searchJiraIssuesUsingJql"
WRITE = "jira__createJiraIssue"


async def test_connected_tool_inputs_and_output_are_written_masked():
    args = {"jql": f"kişi {TCKN}", "fields": {"adet": 5, "etiket": ["a", "b"], "parola": "gizli söz"}, TCKN: "x"}
    runner = mcp.runner(ScriptedModel(tool_call(READ, args, "c1"), answer("Bitti.")))
    store, log = recording(runner)
    await runner.handle(PORTAL, mcp.ask())
    step = (await steps(store))["c1"]
    found = inputs(step)
    assert TCKN not in str(store.rows) and "gizli söz" not in str(store.rows)
    assert found["jql"].startswith("kişi ") and found["[alan]"] == "x"
    assert (found["fields.adet"], found["fields.etiket.0"], found["fields.etiket.1"]) == ("5", "a", "b")
    assert found["fields.parola"] == "[gizlendi]" and step["output"]["text"] == "SCRUM-12 oluşturuldu"
    assert store.rows[0][0] == log.ids[0] and log.records[0][1].detail_on


async def test_secret_field_value_never_reaches_the_masker():
    masker = Masker()
    runner = mcp.runner(ScriptedModel(tool_call(READ, {"token": {"iç": "gizli-1"}, "a": "b"}, "c1"), answer("x")))
    store, _ = recording(runner, masker)
    await runner.handle(PORTAL, mcp.ask())
    assert inputs((await steps(store))["c1"]) == {"token": "[gizlendi]", "a": "b"}
    assert "gizli-1" not in str(masker.sent)


async def test_code_and_uncut_output_and_file_names():
    code = "print(42)\n" + "#" * 2100
    model = ScriptedModel(tool_call("run_code", {"code": code}, "c1"), answer("Hazır."))
    runner = code_runner(model, code_sandbox(), FakeFiles())
    store, log = recording(runner)
    await runner.handle(PORTAL_USER, body(model="assistant:veri"))
    step = (await steps(store))["c1"]
    (field,) = step["inputs"]
    assert field["name"] == "code" and field["state"] in ("cut", "dropped") and len(field["text"]) <= 2010
    assert "toplam: 42" in step["output"]["text"] and [f["text"] for f in step["files"]] == ["rapor.xlsx"]
    assert timeline(log)[0]["id"] == "c1"


async def test_long_output_is_taken_before_the_model_cut():
    """Modele yalnızca çıktının sonu gider; ayrıntıya baştan, yarım değerle başlamadan."""
    from modules.sandbox.contract import ExecOutcome
    sandbox = FakeSandboxes(script=lambda files, argv: ExecOutcome(0, "BAŞ " + "x " * 5000, "", 1, False, False))
    model = ScriptedModel(tool_call("run_code", {"code": "1"}, "c1"), answer("Hazır."))
    runner = code_runner(model, sandbox, FakeFiles())
    store, _ = recording(runner)
    await runner.handle(PORTAL_USER, body(model="assistant:veri"))
    out = (await steps(store))["c1"]["output"]
    assert "BAŞ" in out["text"] and out["state"] == "cut"
    assert "BAŞ" not in str(model.calls[-1][1]["messages"])


async def test_tool_error_is_written_uncut_as_message():
    class Failing(mcp.Client):
        async def call(self, caller, name, arguments, per_user=False):
            return f"{'u' * 290} {TCKN} kaydı yok", True

    runner = mcp.runner(ScriptedModel(tool_call(READ, {"jql": "x"}, "c1"), answer("Olmadı.")), client=Failing())
    store, _ = recording(runner)
    await runner.handle(PORTAL, mcp.ask())
    step = (await steps(store))["c1"]
    assert step["message"]["text"].endswith("kaydı yok") and "output" not in step
    assert not any(TCKN[:n] in step["message"]["text"] for n in range(4, 12))      # 300. karakterde yarım kalmadı


async def test_web_search_keeps_only_the_query_and_found_page_is_hidden():
    model = ScriptedModel(tool_call("web_search", {"query": "KVKK cezası", "count": 3}, "c1"), answer("Bitti."))
    runner = web.runner(model, web.ports())
    store, _ = recording(runner)
    await runner.handle(PORTAL, web.ask())
    step = (await steps(store))["c1"]
    assert step == {"id": "c1", "inputs": [{"name": "query", "text": "KVKK cezası", "state": "full"}]}


async def test_browser_writes_only_the_address():
    model = ScriptedModel(tool_call("browser_navigate", {"url": "https://form.firma.com.tr"}, "c1"), answer("Açık."))
    runner = browsing.runner(model, FakeSandboxes(), browsing.Mcp())
    store, _ = recording(runner)
    await runner.handle(PORTAL, browsing.form_ask())
    assert (await steps(store))["c1"] == {
        "id": "c1", "inputs": [{"name": "url", "text": "https://form.firma.com.tr", "state": "full"}]}


async def test_address_that_came_from_the_web_search_is_not_written():
    url = web.FOUND[0].url
    definition = replace(browsing.WEB_DEF, tools=("web_search",))
    model = ScriptedModel(tool_call("web_search", {"query": "karar"}, "c1"),
                          tool_call("browser_navigate", {"url": url}, "c2"), answer("Açık."))
    runner = browsing.runner(model, FakeSandboxes(), browsing.Mcp(), browsing.Domains(("*",)), definition)
    runner._limits.values |= web.limits().values | runner._limits.values
    runner._engine._prepare._setup._web_search = web.ports()
    store, _ = recording(runner)
    await runner.handle(PORTAL, browsing.form_ask())
    found = await steps(store)
    assert inputs(found["c2"]) == {"url": FROM_SEARCH} and url not in str(store.rows)


async def test_document_search_writes_the_query_and_uncut_titles():
    definition = Definition("medium", "İK", ("search_documents",), 0.1, retrieval_mode=RetrievalMode.AUTO)
    model = ScriptedModel(tool_call("search_documents", {"query": "izin"}, "c1"), answer("Bitti [1]."))
    runner = web.runner(model, None, store=Store(StoredAssistant(web.SLUG, "İK", definition, (COL,))))
    store, _ = recording(runner)
    await runner.handle(PORTAL, web.ask())
    step = (await steps(store))["c1"]
    assert inputs(step)["query"] == "izin" and [t["text"] for t in step["titles"]] == ["izin.md › Madde 2"] and "output" not in step


async def test_sub_task_text_and_inner_steps():
    model = ScriptedModel(tool_call("sub_task", {"skill": "general", "task": "Oku", "expected_output": "liste"}, "c1"),
                          tool_call(READ, {"jql": "x=1"}, "w1"), tool_call("SubTaskResult", RESULT, "sr"),
                          answer("Bitti."))
    runner = mcp.runner(model, ORCH)
    store, _ = recording(runner)
    await runner.handle(PORTAL, mcp.ask())
    found = await steps(store)
    assert inputs(found["c1"]) == {"task": "Oku", "expected_output": "liste"} and "output" not in found["c1"]
    assert inputs(found["c1/w1"]) == {"jql": "x=1"} and set(found) == {"c1", "c1/w1"}


def delegating(*, sealed):
    helper = StoredAssistant("yardimci", "Yardımcı", Definition("medium", "Y", (), 0.1, mcp=("jira",)), ())
    boss = Definition("medium", "P", (), 0.1, delegates=(chain.Delegate("yardimci", "sor"),))
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "yardimci", "question": "ÖZEL SORU"}, "d1"),
                          tool_call(READ, {"jql": "İÇ ALAN"}, "w1"), answer("ALT CEVAP"), answer("Bitti."))
    runner = chain.runner(model, VersionedStore({("yonetici", None): StoredAssistant("yonetici", "P", boss, ()),
                                                 ("yardimci", None): helper}), Pending(), InMemorySaver())
    if sealed:
        resolve = runner._resolver.resolve

        async def one_sealed(caller, model_name, *args, **kw):
            assistant, *rest = await resolve(caller, model_name, *args, **kw)
            return (replace(assistant, sealed=True, hide_tools=True) if assistant.slug == "yardimci" else assistant,
                    *rest)
        runner._resolver.resolve = one_sealed
    return runner


@pytest.mark.parametrize("sealed", [False, True])
async def test_sealed_sub_assistant_content_is_never_captured(sealed):
    runner, masker = delegating(sealed=sealed), Masker()
    store, _ = recording(runner, masker)
    await runner.handle(PORTAL, chain.ask("x", model="assistant:yonetici"))
    found = await steps(store)
    if sealed:
        assert found == {} and masker.sent == []
    else:
        assert inputs(found["d1"]) == {"question": "ÖZEL SORU"} and inputs(found["d1/w1"]) == {"jql": "İÇ ALAN"}
    assert "ALT CEVAP" not in str(store.rows)


async def test_sealed_root_writes_an_empty_row():
    masker = Masker()
    runner = seal(mcp.runner(ScriptedModel(tool_call(READ, {"jql": "GİZLİ"}, "c1"), answer("Bitti."))))
    store, _ = recording(runner, masker)
    await runner.handle(PORTAL, mcp.ask())
    assert await steps(store) == {} and len(store.rows) == 1 and masker.sent == []


async def test_made_up_tool_and_plan_text_are_not_captured():
    model = plans.Model(tool_call(MADE_UP, {"a": "UYDURMA"}, "x"), plans.PLAN_CALL,
                        plans.plan(plans.step("ADIM METNİ")), plans.done(), answer("Bitti."))
    runner, masker = plans.build(model), Masker()
    store, _ = recording(runner, masker)
    await runner.handle(PORTAL, mcp.ask("KULLANICI SORUSU"))
    assert await steps(store) == {}
    assert masker.sent == []


async def test_approved_write_shows_the_edited_input_in_its_own_run():
    pending = Pending()
    model = ScriptedModel(tool_call(WRITE, {"projectKey": "ESKİ", "not": "silinecek"}, "c1"), answer("Açıldı."))
    runner = mcp.runner(model, pending=pending)
    store, log = recording(runner)
    out = await runner.handle(PORTAL, mcp.ask())
    card = out.body["metadata"]["pending_action"]["id"]
    assert inputs((await steps(store))["c1"])["projectKey"] == "ESKİ"
    await runner.handle(PORTAL, mcp.ask(hisar_action={"id": card, "decision": "edit",
                                                      "args": {"projectKey": "YENİ"}}))
    step = (await steps(store))["c1"]
    assert inputs(step) == {"projectKey": "YENİ"} and step["output"]["text"] == "SCRUM-12 oluşturuldu"
    assert [r[0] for r in store.rows] == log.ids and len(log.ids) == 2


@pytest.mark.parametrize("case", ["api", "eval", "off"])
async def test_nothing_is_captured_outside_the_scope(case):
    model = ScriptedModel(tool_call(READ, {"jql": "x"}, "c1"), answer("Bitti."))
    runner = mcp.runner(model)
    store, log = recording(runner, **({"run_detail_allowed": 0} if case == "off" else {}))
    meta = {"hisar_channel": "eval"} if case == "eval" else {}
    await runner.handle(API if case == "api" else PORTAL, mcp.ask(**meta))
    await drain()
    assert store.rows == [] and not log.records[-1][1].detail_on


@pytest.mark.parametrize("channel", list(Channel))
async def test_only_portal_and_task_runs_are_recorded_and_never_a_draft(channel):
    recorder, limits = RunDetailRecorder(Masker(), Details()), Limits(**DETAIL)
    ctx = RunContext(PORTAL, channel)
    assert (await recorder.open(ctx, limits) is not None) == (channel in (Channel.PORTAL, Channel.TASK))
    assert await recorder.open(replace(ctx, draft=True), limits) is None


def test_checkpoint_share_belongs_to_the_run_and_carries_the_found_pages():
    trail = RunTrail(details=RunDetailLog(200, 2000, is_secret_name))
    for call in ("c1", "c1/w1", "c10"):
        trail.details.set_inputs(call, {"a": call})
    share = json.loads(json.dumps(detail_share(trail, "c1", {"https://a.b"}, "koşu")))
    for run, kept in (("koşu", ["c1", "c1/w1"]), ("başka", [])):
        back = RunTrail(details=RunDetailLog(200, 2000, is_secret_name))
        restore_details(share, back, run)
        assert list(back.details.fitted()[0]) == kept and back.pages == ({"https://a.b"} if kept else set())
    closed = RunTrail()                                     # kayıt kapalı: yalnız adresler taşınır
    assert detail_share(closed, "c1", {"https://a.b"}, "koşu")["hisar_detail"]["entries"] == {}
    assert detail_share(closed, "c1", (), "koşu") == {}


async def test_detail_is_not_in_the_answer_stream_run_record_or_history():
    """K8: ham metin yalnızca maskeleyiciye gider. Koşunun gövdesi, akışı ve kaydı, kayıt kapalıyken ne ise o."""
    async def outputs(*, on):
        saver, rid = InMemorySaver(), uuid.UUID(int=7)
        model = ScriptedModel(*[tool_call("run_code", {"code": "print(42)"}, "c1"), answer("Hazır.")] * 2)
        runner = code_runner(model, code_sandbox(), FakeFiles(), checkpoints=checkpoints_of(saver))
        store, log = recording(runner, run_detail_allowed=int(on))
        done = await runner.handle(PORTAL_USER, body(model="assistant:veri"), run_id=rid)
        stream = await runner.handle(PORTAL_USER, body(model="assistant:veri", stream=True), run_id=rid)
        streamed = b"".join([c async for c in stream.chunks]).decode()
        await drain()
        assert len(store.rows) == 2 * on
        return json.dumps(done.body, default=str), streamed, log.records, model.calls

    def shape(text):
        return len(text), "hisar_detail" in text

    on, off = await outputs(on=True), await outputs(on=False)
    assert "hisar_detail" not in on[0] + on[1] + str(on[2]) + str(on[3])
    for i in (0, 1):
        assert abs(shape(on[i])[0] - shape(off[i])[0]) <= 8                 # süre basamakları dışında aynı
    strip = [[{k: v for k, v in e.items() if k != "ms"} for e in r[1].timeline] for r in on[2]]
    assert strip == [[{k: v for k, v in e.items() if k != "ms"} for e in r[1].timeline] for r in off[2]]


async def test_recovered_run_writes_the_earlier_steps_and_keeps_found_pages():
    """Süreç, web araması bittikten sonra düşer: yeni süreç ayrıntıyı ve bulunan adresleri checkpoint'ten alır."""
    model = ScriptedModel(tool_call("web_search", {"query": "KVKK"}, "c1"), tool_call("calculate", {"expression": "1+1"},
                                                                                     "c2"), answer("Bitti."))
    stuck, saver, rid, complete = asyncio.Event(), InMemorySaver(), uuid.uuid4(), model.complete

    async def stall_second(caller, request):
        if len(model.calls) == 1 and not stuck.is_set():
            stuck.set()
            await asyncio.sleep(3600)
        return await complete(caller, request)
    model.complete = stall_second

    def make():
        made = web.runner(model, web.ports(), replace(web.WEB_DEF, tools=("web_search", "calculate")))
        made._engine._checkpoints = checkpoints_of(saver)
        return made, *recording(made)
    first, _, _ = make()
    work = asyncio.create_task(first.handle(PORTAL, web.ask(), run_id=rid, durable=True))
    await asyncio.wait_for(stuck.wait(), 5)
    work.cancel()
    await asyncio.gather(work, return_exceptions=True)
    second, store, _ = make()
    await second.handle(PORTAL, web.ask(), run_id=rid, durable=True, recovering=True)
    found = await steps(store)
    assert inputs(found["c1"]) == {"query": "KVKK"} and found["c2"]["message"]["text"]


async def test_parallel_calls_keep_their_own_inputs():
    model = ScriptedModel(calls(("a", READ, {"jql": "bir"}), ("b", READ, {"jql": "iki"})), answer("Bitti."))
    runner = mcp.runner(model)
    store, _ = recording(runner)
    await runner.handle(PORTAL, mcp.ask())
    assert {k: inputs(s)["jql"] for k, s in (await steps(store)).items()} == {"a": "bir", "b": "iki"}
