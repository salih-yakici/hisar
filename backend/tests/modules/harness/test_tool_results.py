"""Kayıpsız araç çıktısı (BG adım 3, K1–K4): başvurulu yer tutucu, `ToolResultStore` (özetten önce kopya) ve
`read_tool_result` — sahte model geçidiyle gerçek çerçeve (create_agent + ara katmanlar); iç fonksiyon mock'lanmaz."""
import json
import logging
import uuid
from dataclasses import replace
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command, interrupt

from hisar_core.errors import AppError
from modules.harness.domain.browser import PAGE_CLEARED
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.context import READ_TOOL_RESULT, compacted
from modules.harness.ports import StoredAssistant
from modules.harness.services.context_summary import (
    PREVIOUS_SUMMARY_ID,
    context_summary,
    summary_keep_tokens,
    summary_message,
)
from modules.harness.services.gateway_model import GatewayChatModel
from modules.harness.services.harness import HisarMiddleware, build_agent, context_budget, hisar_tool
from modules.harness.services.harness_tools import READ_TOOL_RESULT_SCHEMA, read_tool
from modules.harness.services.token_budget import ResultClearing, clear_tool_results, compact_tool_results
from modules.harness.services.tool_results import (
    BROWSER_REF,
    NOTHING_SAVED,
    RESULTS_KEY,
    UNKNOWN_REF,
    ToolResultStore,
    read_result,
)
from modules.studio.contract import Definition, PlanMode
from tests.modules.harness.test_agent_runner import CALLER as RUNNER_CALLER
from tests.modules.harness.test_agent_runner import Limits, ScriptedModel, Store, answer, body, runner, tool_call

CALLER = CallerKey(key="sk-acme", tenant_id=uuid.uuid4(), alias="acme")


def _schema(name):
    return {"type": "function", "function": {"name": name, "description": f"{name} aracı",
                                             "parameters": {"type": "object", "properties": {"q": {"type": "string"}}}}}


def _calls(*calls):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
        for cid, name, args in calls]}


def _read(cid, ref=None):
    return _calls((cid, READ_TOOL_RESULT, {"ref": ref} if ref is not None else {}))


class Gateway:
    """Betikli model geçidi; özet modelinin isteğine (sistem iletisi yok) sabit özetle cevap verir."""

    def __init__(self, *script):
        self.script, self.bodies = list(script), []

    async def complete(self, caller, body):
        self.bodies.append(json.loads(json.dumps(body)))
        if not any(m["role"] == "system" for m in body["messages"]):
            return {"choices": [{"message": {"role": "assistant", "content": "## AMAÇ\narama"}}], "usage": {}}
        message = self.script.pop(0) if self.script else {"role": "assistant", "content": "bitti"}
        return {"choices": [{"message": message}], "usage": {}}


def _outputs(**texts):
    async def run(name, args):
        return texts[str(args.get("q"))]
    return run


def _with_artifact(name, run):
    """Ürünün iz katmanı gibi `artifact` taşıyan araç (`content_and_artifact`): artifact = argümanlar."""
    async def call(q: str = "") -> tuple[str, dict]:
        return await run(name, {"q": q}), {"q": q}
    return StructuredTool.from_function(coroutine=call, name=name, description=f"{name} aracı",
                                        response_format="content_and_artifact")


def _agent(gateway, run, *, room=None, names=("ara",), summary=None, store=True, saver=None, clearing=None,
           artifacts=False):
    model = GatewayChatModel(gateway=gateway, caller=CALLER, model_name="hisar-x")
    tools = [_with_artifact(n, run) if artifacts else hisar_tool(_schema(n), lambda args, n=n: run(n, args))
             for n in names]
    if store:
        tools.append(read_tool())
    middleware = HisarMiddleware(allowed=[t.name for t in tools], max_turns=8, on_response=lambda m: None)
    layers = [middleware, *([ToolResultStore()] if store else []), *([clearing] if clearing else []),
              *([summary] if summary else []),
              *([context_budget(room, lambda used: None)] if room else [])]
    return build_agent(model, tools, "S", layers, checkpointer=saver)


def _tool_texts(body):
    return [m["content"] for m in body["messages"] if m["role"] == "tool"]


async def test_compacted_output_is_read_back_verbatim():
    gw = Gateway(_calls(("c1", "ara", {"q": "a"})), _calls(("c2", "ara", {"q": "b"})), _read("r1", "c1"))
    a, b = "A" * 6000, "B" * 6000
    out = await _agent(gw, _outputs(a=a, b=b), room=3000).ainvoke({"messages": [HumanMessage("ara")]})
    assert _tool_texts(gw.bodies[2]) == [compacted("c1", "ara", 6000), b]          # c1 kesildi, başvurulu
    assert _tool_texts(gw.bodies[3])[-1] == a                                        # okuma aynen
    assert out["messages"][-1].content == "bitti"


async def test_listing_shows_sizes_and_skips_browser_and_read_results():
    gw = Gateway(_calls(("c1", "ara", {"q": "a"}), ("b1", "browser_snapshot", {"q": "p"})), _read("r1", "c1"),
                 _read("r2"))
    await _agent(gw, _outputs(a="A" * 900, p="sayfa"), names=("ara", "browser_snapshot")).ainvoke(
        {"messages": [HumanMessage("ara")]})
    listing = _tool_texts(gw.bodies[3])[-1]
    assert "ref=c1 · ara · 900 karakter" in listing and "yalnızca cevap için gereken sonucu oku" in listing
    assert "b1" not in listing and "r1" not in listing


def test_unknown_and_browser_refs_get_explicit_errors():
    state = {"messages": [HumanMessage("s"), AIMessage("", tool_calls=[{"id": "b1", "name": "browser_snapshot",
                                                                         "args": {}}]),
                          ToolMessage("SAYFA-AĞACI", tool_call_id="b1", name="browser_snapshot")]}
    browser, found = read_result(state, "b1")
    assert "adresi yeniden aç" in browser and "SAYFA-AĞACI" not in browser and not found
    unknown, found = read_result(state, "yok-1")
    assert unknown.startswith("Araç başarısız") and "ref vermeden" in unknown and not found
    assert read_result({"messages": [HumanMessage("s")]}, "") == ("Bu koşuda okunabilir araç sonucu yok.", True)


async def test_output_dropped_by_summary_is_read_back_from_the_copy():
    """K2: özet eski iletileri durumdan siler; kopya özetten önce alınır, okuma aynen döner."""
    texts = {k: k.upper() * 3000 for k in ("a", "b", "c")}
    gw = Gateway(_calls(("c1", "ara", {"q": "a"})), _calls(("c2", "ara", {"q": "b"})),
                 _calls(("c3", "ara", {"q": "c"})), _read("r1", "c1"))
    model = GatewayChatModel(gateway=gw, caller=CALLER, model_name="hisar-x")
    summary = context_summary(model, trigger_tokens=1500, room=20000,
                              keep_tokens=summary_keep_tokens(1500, 40, 200), summary_tokens=200)
    out = await _agent(gw, _outputs(**texts), summary=summary).ainvoke({"messages": [HumanMessage("ara")]})
    assert "c1" not in {m.tool_call_id for m in out["messages"] if isinstance(m, ToolMessage)}   # özetlendi
    assert out[RESULTS_KEY]["c1"] == {"tool": "ara", "text": texts["a"]}
    read = next(m for m in out["messages"] if isinstance(m, ToolMessage) and m.tool_call_id == "r1")
    assert read.content == texts["a"] and "r1" not in out[RESULTS_KEY]             # okuma sonucu kopyalanmaz


async def test_new_run_in_thread_starts_with_an_empty_copy():
    """Ş4: thread'in ikinci koşusu öncekinin çıktısını kopyalamaz; alan `before_agent`'ta sıfırlanır."""
    saver, config = InMemorySaver(), {"configurable": {"thread_id": "t1"}}
    gw = Gateway(_calls(("c1", "ara", {"q": "a"})), {"role": "assistant", "content": "ilk"},
                 _calls(("c2", "ara", {"q": "b"})))
    agent = _agent(gw, _outputs(a="A" * 50, b="B" * 50), saver=saver)
    first = await agent.ainvoke({"messages": [HumanMessage("bir")]}, config=config)
    assert set(first[RESULTS_KEY]) == {"c1"}
    second = await agent.ainvoke({"messages": [HumanMessage("iki")]}, config=config)
    assert set(second[RESULTS_KEY]) == {"c2"}
    assert any(isinstance(m, ToolMessage) and m.tool_call_id == "c1" for m in second["messages"])   # thread'de duruyor


def test_previous_turn_ref_fails_openly():
    """BGD s4 (portal konuşması): saklı özet sonraki koşuya başta gider; özetteki önceki turun başvurusu bu koşuda
    okunamaz (açık hata, liste boş)."""
    state = {"messages": [summary_message("## ÜRETİLENLER\nara sonucu ref=c1 (VLAN 318)", PREVIOUS_SUMMARY_ID),
                          HumanMessage("yeni soru")], RESULTS_KEY: {}}
    assert read_result(state, "c1") == (UNKNOWN_REF.format(ref="c1"), False)
    assert read_result(state, "") == (NOTHING_SAVED, True)


async def test_previous_run_ref_in_thread_fails_openly_after_summary():
    """BGD s4 (aynı thread): ilk koşuda özet `c1`'i durumdan siler; ikinci koşu yeni girdiyle boş kopyayla başlar,
    özetteki `c1` başvurusuyla okuma açık hata verir ve içerik geri gelmez."""
    saver, config = InMemorySaver(), {"configurable": {"thread_id": "t-onceki"}}
    texts = {k: k.upper() * 3000 for k in ("a", "b", "c")}
    gw = Gateway(_calls(("c1", "ara", {"q": "a"})), _calls(("c2", "ara", {"q": "b"})),
                 _calls(("c3", "ara", {"q": "c"})), {"role": "assistant", "content": "ilk"}, _read("r1", "c1"))
    model = GatewayChatModel(gateway=gw, caller=CALLER, model_name="hisar-x")
    summary = context_summary(model, trigger_tokens=1500, room=20000,
                              keep_tokens=summary_keep_tokens(1500, 40, 200), summary_tokens=200)
    agent = _agent(gw, _outputs(**texts), summary=summary, saver=saver)
    first = await agent.ainvoke({"messages": [HumanMessage("ara")]}, config=config)
    assert "c1" not in {m.tool_call_id for m in first["messages"] if isinstance(m, ToolMessage)}  # özetlendi
    second = await agent.ainvoke({"messages": [HumanMessage("c1'deki değer neydi?")]}, config=config)
    read = next(m for m in second["messages"] if isinstance(m, ToolMessage) and m.tool_call_id == "r1")
    assert read.content == UNKNOWN_REF.format(ref="c1")
    assert "c1" not in second[RESULTS_KEY]


async def test_resume_from_checkpoint_without_the_field_reads_from_messages():
    """Ş4: alanı olmayan eski checkpoint'ten devam (`before_agent` koşmaz): okuma `messages`'tan, katman kopyalamaya
    başlar."""
    saver, config = InMemorySaver(), {"configurable": {"thread_id": "eski"}}

    async def run(name, args):
        if name == "onay":
            return str(interrupt({"soru": "onay?"}))
        return "A" * 500
    old = Gateway(_calls(("c1", "ara", {"q": "a"})), _calls(("k1", "onay", {"q": "x"})))
    await _agent(old, run, names=("ara", "onay"), store=False, saver=saver).ainvoke(
        {"messages": [HumanMessage("ara")]}, config=config)
    values = (await saver.aget_tuple(config)).checkpoint["channel_values"]
    assert RESULTS_KEY not in values
    new = Gateway(_read("r1", "c1"))
    out = await _agent(new, run, names=("ara", "onay"), saver=saver).ainvoke(Command(resume="tamam"), config=config)
    assert _tool_texts(new.bodies[1])[-1] == "A" * 500
    assert set(out[RESULTS_KEY]) == {"c1", "k1"}


async def test_store_returns_no_update_without_new_tool_messages():
    layer = ToolResultStore()
    msgs = [HumanMessage("s"), AIMessage("", tool_calls=[{"id": "c1", "name": "ara", "args": {}}]),
            ToolMessage("x", tool_call_id="c1", name="ara")]
    assert await layer.abefore_model({"messages": msgs[:1]}, None) is None
    update = await layer.abefore_model({"messages": msgs}, None)
    assert update == {RESULTS_KEY: {"c1": {"tool": "ara", "text": "x"}}}
    assert await layer.abefore_model({"messages": msgs, RESULTS_KEY: update[RESULTS_KEY]}, None) is None
    old_run = [HumanMessage("önce"), *msgs[1:], HumanMessage("şimdi")]                  # önceki koşunun çıktısı
    assert await layer.abefore_model({"messages": old_run}, None) is None


async def test_read_tool_counts_against_per_tool_limit():
    """Araç başına sınır okuma ile özet arasındaki döngüyü keser (`agent_calls_per_tool`)."""
    general = StoredAssistant("hesap", "Hesap", Definition("medium", "Sen hesap asistanısın.", ("calculate",), 0.1), ())
    model = ScriptedModel(tool_call("calculate", {"expression": "1+1"}), tool_call(READ_TOOL_RESULT, {"ref": "c1"},
                                                                                   cid="r1"),
                          tool_call(READ_TOOL_RESULT, {"ref": "c1"}, cid="r2"), answer("2"))
    await runner(model, limits=Limits(agent_calls_per_tool=1), store=Store(general)).handle(
        RUNNER_CALLER, body(model="assistant:hesap"))
    tools = [m for m in model.calls[3][1]["messages"] if m["role"] == "tool"]
    assert "2" in tools[1]["content"] and "limit" in tools[2]["content"].lower()


async def test_toolless_run_gets_only_the_clock_tool_and_no_layer(monkeypatch):
    """K4′: araçsız asistanda okuma aracı ve kopya katmanı yoktur; modele yalnızca saat aracı gider (KSD2 K4)."""
    from modules.harness.services import run_graph
    built = []
    original = run_graph.build_agent

    def capture(*args, **kwargs):
        built.append(args[3])
        return original(*args, **kwargs)
    monkeypatch.setattr(run_graph, "build_agent", capture)
    bare = StoredAssistant("sohbet", "Sohbet", Definition("medium", "Sen sohbet asistanısın.", (), 0.1), ())
    model = ScriptedModel(answer("Merhaba"))
    await runner(model, store=Store(bare)).handle(RUNNER_CALLER, body(model="assistant:sohbet"))
    assert [t["function"]["name"] for t in model.calls[0][1]["tools"]] == ["current_time"]
    assert built and not any(isinstance(layer, ToolResultStore) for layer in built[0])


async def test_parallel_compacted_output_reads_verbatim_or_fails_openly():
    """Ş11 (BGD sürüm 2): (a) paralel sonuçlar kendi turunda birlikte sığıyorsa ikisi de aynen gider, sonraki turda en
    eskiden kesilir, okunursa aynen gelir; (c) birlikte sığmıyorsa eski kural: sonuncu olmayan ilk geçişte kesilir,
    sonuncu aynen, hata yok, okunursa aynen; (b) okunan büyük sonuç sığmazsa koşu açık `context_too_long` ile biter.
    Kırpılmış metin hiçbir istekte modele gitmez."""
    def check(bodies, full):                     # çıktıdan türeyen her metin ya tamamı ya hiç (yer tutucu)
        for b in bodies:
            assert all(text == full for text in _tool_texts(b) if text[:1] == full[:1])

    small, other, third = "S" * 3000, "O" * 3000, "C" * 3000
    gw = Gateway(_calls(("p1", "ara", {"q": "s"}), ("p2", "ara", {"q": "o"})), _calls(("c3", "ara", {"q": "c"})),
                 _read("r1", "p1"))
    await _agent(gw, _outputs(s=small, o=other, c=third), room=3000).ainvoke({"messages": [HumanMessage("ara")]})
    assert _tool_texts(gw.bodies[1]) == [small, other]                                 # (a) kendi turunda aynen
    assert _tool_texts(gw.bodies[2])[0] == compacted("p1", "ara", 3000)               # sonraki turda kesildi
    assert _tool_texts(gw.bodies[3])[-1] == small                                      # okuma aynen
    check(gw.bodies, small)

    small, other = "S" * 6000, "O" * 6000
    gw = Gateway(_calls(("p1", "ara", {"q": "s"}), ("p2", "ara", {"q": "o"})), _read("r1", "p1"))
    await _agent(gw, _outputs(s=small, o=other), room=3000).ainvoke({"messages": [HumanMessage("ara")]})
    assert _tool_texts(gw.bodies[1]) == [compacted("p1", "ara", 6000), other]         # (c) ilk geçişte, hata yok
    assert _tool_texts(gw.bodies[2])[-1] == small                                      # okuma aynen
    check(gw.bodies, small)

    big = "B" * 15000                                                                  # ~5000 token > bütçe
    gw = Gateway(_calls(("p1", "ara", {"q": "b"}), ("p2", "ara", {"q": "o"})), _read("r1", "p1"))
    with pytest.raises(AppError) as e:
        await _agent(gw, _outputs(b=big, o=other), room=3000).ainvoke({"messages": [HumanMessage("ara")]})
    assert e.value.code == "context_too_long" and len(gw.bodies) == 2                 # (b) açık hata
    check(gw.bodies, big)


def test_description_and_listing_carry_size_and_read_only_if_needed():
    description = READ_TOOL_RESULT_SCHEMA["function"]["description"]
    assert "karakter sayısı" in description and "tahmin etme" in description
    assert "yalnızca cevap için gereken sonucu oku" in description and "art arda okuma" in description
    state = {"messages": [HumanMessage("s"), AIMessage("", tool_calls=[{"id": "c1", "name": "ara", "args": {}}]),
                          ToolMessage("x" * 1234, tool_call_id="c1", name="ara")],
             RESULTS_KEY: {"c0": {"tool": "ara", "text": "y" * 77}}}
    listing, _ = read_result(state, "")
    assert "ref=c0 · ara · 77 karakter · bağlamdan çıktı" in listing and "ref=c1 · ara · 1234 karakter" in listing
    assert "yalnızca cevap için gereken sonucu oku" in listing


def test_state_out_never_shows_the_copy():
    from modules.harness.services.thread_service import state_out
    tup = SimpleNamespace(checkpoint={"channel_values": {"messages": [HumanMessage("s")],
                                                         RESULTS_KEY: {"c1": {"tool": "ara", "text": "GİZLİ-ÇIKTI"}}},
                                      "ts": None},
                          pending_writes=[], config={"configurable": {}}, parent_config=None, metadata={})
    shown = state_out(uuid.uuid4(), tup)
    assert set(shown["values"]) == {"messages"} and "GİZLİ-ÇIKTI" not in json.dumps(shown, default=str)


async def test_read_logs_no_content(caplog):
    secret = "GİZLİ-İÇERİK-" * 20
    gw = Gateway(_calls(("c1", "ara", {"q": "a"})), _read("r1", "c1"), _read("r2", "yok"), _read("r3"))
    with caplog.at_level(logging.DEBUG):
        await _agent(gw, _outputs(a=secret)).ainvoke({"messages": [HumanMessage("ara")]})
    reads = [r for r in caplog.records if r.getMessage() == "agent.tool_result_read"]
    assert [(r.found, r.chars > 0) for r in reads] == [(True, True), (False, False), (True, True)]
    assert all("GİZLİ" not in json.dumps(vars(r), default=str) for r in caplog.records)


async def test_checkpoint_keeps_the_copy_in_the_persistent_shape_and_summary_drop_is_read_back():
    """Kalıcı ad ve biçim (§4.2.12): gerçek koşudan sonra checkpoint'in `channel_values["hisar_tool_results"]` değeri
    {tool_call_id: {"tool", "text"}}. Özet yolu (temizleme katmanı olmadan: kopya → özet → bütçe, kademeli): özetin
    durumdan sildiği çıktı, özetten önce kopyalandığı için aynen geri okunur."""
    saver, config = InMemorySaver(), {"configurable": {"thread_id": "kalici"}}
    texts = {k: k.upper() * 3000 for k in ("a", "b", "c")}
    gw = Gateway(_calls(("c1", "ara", {"q": "a"})), _calls(("c2", "ara", {"q": "b"})),
                 _calls(("c3", "ara", {"q": "c"})), _read("r1", "c1"))
    model = GatewayChatModel(gateway=gw, caller=CALLER, model_name="hisar-x")
    room, threshold = 20000, 1500
    summary = context_summary(model, trigger_tokens=threshold, room=room,
                              keep_tokens=summary_keep_tokens(threshold, 40, 200), summary_tokens=200)
    tools = [hisar_tool(_schema("ara"), lambda args: _outputs(**texts)("ara", args)), read_tool()]
    agent = build_agent(model, tools, "S", [
        HisarMiddleware(allowed=[t.name for t in tools], max_turns=8, on_response=lambda m: None), ToolResultStore(),
        summary, context_budget(room, lambda used: None, step=room - threshold)], checkpointer=saver)
    out = await agent.ainvoke({"messages": [HumanMessage("ara")]}, config=config)
    assert "c1" not in {m.tool_call_id for m in out["messages"] if isinstance(m, ToolMessage)}   # özet sildi
    read = next(m for m in out["messages"] if isinstance(m, ToolMessage) and m.tool_call_id == "r1")
    assert read.content == texts["a"]
    stored = (await saver.aget_tuple(config)).checkpoint["channel_values"]["hisar_tool_results"]
    assert RESULTS_KEY == "hisar_tool_results" and set(stored) >= {"c1", "c2", "c3"} and "r1" not in stored
    assert all(set(v) == {"tool", "text"} and v["tool"] == "ara" for v in stored.values())
    assert stored["c1"]["text"] == texts["a"]


def _engine_run(model, assistant):
    from modules.harness.domain.run_context import RunContext
    return runner(model)._engine.run(RunContext(caller=RUNNER_CALLER), assistant,
                                     [{"role": "user", "content": "1+1 kaç?"}], (), None)


async def test_read_writes_its_own_step_and_the_trace_follows_it():
    """Sürüm 8: okuma `search_tools` gibi kendi adımını yazar (girdi yalnızca ref, içerik yok); koşu izi adımdan
    kurulur, "failed" yalnızca bulunamayan başvuruda."""
    from modules.harness.domain import assistant as assistants
    from modules.harness.domain.agent import Step
    model = ScriptedModel(tool_call("calculate", {"expression": "1+1"}),
                          tool_call(READ_TOOL_RESULT, {"ref": "c1"}, cid="r1"),
                          tool_call(READ_TOOL_RESULT, {"ref": "yok"}, cid="r2"), tool_call(READ_TOOL_RESULT, {}, cid="r3"),
                          answer("2"))
    # Plan kapalı: genel asistanın plana yükseltmesi (PY, üç araç çağrısında) okuma mekaniğinin dışında
    result = await _engine_run(model, replace(assistants.GENERAL_ASSISTANT, plan_mode=PlanMode.OFF))
    reads = [s for s in result.steps if s.tool == READ_TOOL_RESULT]
    assert reads == [Step(READ_TOOL_RESULT, {"ref": "c1"}, True, None), Step(READ_TOOL_RESULT, {"ref": "yok"}, False,
                                                                           "failed"),
                     Step(READ_TOOL_RESULT, {}, True, None)]
    assert all(s.count is None and not s.empty and s.output is None for s in reads)
    traced = [(e["ok"], e.get("error")) for e in result.trace if e.get("k") == "tool" and e["tool"] == READ_TOOL_RESULT]
    assert traced == [(True, None), (False, "failed"), (True, None)]


async def test_sealed_assistant_read_step_is_stripped():
    from modules.harness.domain import assistant as assistants
    from modules.harness.domain.agent import Step
    model = ScriptedModel(tool_call("calculate", {"expression": "1+1"}),
                          tool_call(READ_TOOL_RESULT, {"ref": "c1"}, cid="r1"), answer("2"))
    result = await _engine_run(model, replace(assistants.GENERAL_ASSISTANT, sealed=True))
    assert [s for s in result.steps if s.tool == READ_TOOL_RESULT] == [Step(READ_TOOL_RESULT, {}, True, None)]


def test_successful_read_does_not_change_the_source_guard():
    """Kaynak koruması değişmez: okuma dayanaklı adım sayılmaz, kaynaksız koşunun "bulunamadı" kararı aynı."""
    from modules.harness.domain import assistant as assistants
    from modules.harness.domain.agent import Step
    from modules.harness.domain.grounding import ungrounded
    guarded = replace(assistants.DOCUMENT_ASSISTANT, require_sources=True)
    search = [Step("search_documents", {"query": "izin"}, True, None, count=0, empty=True)]
    read = [*search, Step(READ_TOOL_RESULT, {"ref": "c1"}, True, None)]
    kwargs = {"attached": False, "decided": False, "needs_documents": True}
    assert ungrounded(guarded, search, [], **kwargs) is True
    assert ungrounded(guarded, read, [], **kwargs) is True


def _ran(*outputs, human="ara"):
    """Bu koşu: kullanıcı iletisi, her çıktı ayrı turda (`c1`, `c2`, …), son tur son `AIMessage`'tan sonra."""
    messages: list = [HumanMessage(human)]
    for i, text in enumerate(outputs, 1):
        messages += [AIMessage("", tool_calls=[{"id": f"c{i}", "name": "ara", "args": {}}], id=f"a{i}"),
                     ToolMessage(text, tool_call_id=f"c{i}", name="ara", id=f"t{i}", artifact={"adım": i})]
    return messages


def test_clearing_is_oldest_first_to_target_and_keeps_last_turn_and_previous_runs():
    """BGD sürüm 5: yalnızca bu koşunun son tur öncesi iletileri, en eskiden, hedefe inene kadar; kimlik, ad ve
    `artifact` aynen, içerik başvurulu yer tutucu, çerçevenin işareti var. Önceki koşu ve son tur dokunulmaz."""
    previous = [HumanMessage("önce"), AIMessage("", tool_calls=[{"id": "p1", "name": "ara", "args": {}}], id="pa"),
                ToolMessage("P" * 6000, tool_call_id="p1", name="ara", id="pt")]
    messages = previous + _ran("A" * 6000, "B" * 6000, "C" * 6000)
    one = clear_tool_results(messages, target=messages_tokens(messages) - 1500)
    assert [m.tool_call_id for m in one] == ["c1"]                                     # en eski, hedefe yetti
    assert one[0].id == "t1" and one[0].name == "ara" and one[0].artifact == {"adım": 1}
    assert one[0].content == compacted("c1", "ara", 6000)
    assert one[0].response_metadata["context_editing"]["cleared"] is True
    every = clear_tool_results(messages, target=0)
    assert [m.tool_call_id for m in every] == ["c1", "c2"]                             # c3 son tur, p1 önceki koşu
    assert clear_tool_results(messages, target=messages_tokens(messages)) == []        # hedefin altında: dokunmaz
    read = messages + [AIMessage("", tool_calls=[{"id": "r1", "name": READ_TOOL_RESULT, "args": {"ref": "c1"}}],
                                 id="ra"), ToolMessage("A" * 6000, tool_call_id="r1", name=READ_TOOL_RESULT, id="rt"),
                       AIMessage("", tool_calls=[{"id": "c4", "name": "ara", "args": {}}], id="a4"),
                       ToolMessage("D" * 6000, tool_call_id="c4", name="ara", id="t4")]
    assert [m.tool_call_id for m in clear_tool_results(read, target=0)] == ["c1", "c2", "c3"]   # okuma sonucu kalır


def messages_tokens(messages):
    from modules.harness.services.token_budget import TOKEN_COUNTER
    return TOKEN_COUNTER(messages)


async def test_clearing_layer_acts_from_trigger_and_skips_cleared():
    """Eşik özetle aynı sınır (eşiğe ulaşınca önce temizleme); temizlenmiş ileti yeniden temizlenmez, bütçe kesmesi de
    kesmez. Çıktı büyük: yer tutucunun yer tutucusu kısalır, koruma olmasa test düşer."""
    messages = _ran("A" * 300000, "B" * 300000, "C" * 300000)
    total = messages_tokens(messages)
    assert await ResultClearing(trigger=total + 1, target=0).abefore_model({"messages": messages}, None) is None
    update = await ResultClearing(trigger=total, target=0).abefore_model({"messages": messages}, None)
    assert [m.tool_call_id for m in update["messages"]] == ["c1", "c2"]
    done = [next((u for u in update["messages"] if u.id == m.id), m) for m in messages]
    assert await ResultClearing(trigger=0, target=0).abefore_model({"messages": done}, None) is None   # yeniden yok
    convo, count = compact_tool_results(done, budget=1)                                 # bütçe kesmesi de atlar
    assert [m.content for m in convo if isinstance(m, ToolMessage)][:2] == [u.content for u in update["messages"]]
    assert count == 0                                       # son tur tek ileti (en son araç iletisi kesilmez)


def test_cleared_message_reads_from_the_copy_and_lists_as_gone():
    messages = _ran("A" * 900, "B" * 50)
    short = clear_tool_results(messages, target=0)[0]
    state = {"messages": [short if m.id == short.id else m for m in messages],
             RESULTS_KEY: {"c1": {"tool": "ara", "text": "A" * 900}}}
    assert read_result(state, "c1") == ("A" * 900, True)                               # yer tutucu değil, kopya
    assert "ref=c1 · ara · 900 karakter · bağlamdan çıktı" in read_result(state, "")[0]
    assert read_result({"messages": state["messages"], RESULTS_KEY: {}}, "c1") == (UNKNOWN_REF.format(ref="c1"), False)


async def test_cleared_message_without_copy_is_not_copied_and_fails_openly():
    """Savunma (sürüm 6): kopyası olmayan temizlenmiş ileti kopyalanmaz (yer tutucu "kopya" olmaz); okuma açık hata,
    listede yok."""
    messages = _ran("A" * 900, "B" * 50)
    short = clear_tool_results(messages, target=0)[0]
    state = {"messages": [short if m.id == short.id else m for m in messages], RESULTS_KEY: {}}
    update = await ToolResultStore().abefore_model(state, None)
    assert update is not None and "c1" not in update[RESULTS_KEY] and "c2" in update[RESULTS_KEY]
    state[RESULTS_KEY] = update[RESULTS_KEY]
    assert read_result(state, "c1") == (UNKNOWN_REF.format(ref="c1"), False)
    assert "ref=c1" not in read_result(state, "")[0]


def test_cleared_browser_output_becomes_page_cleared_and_reads_as_browser_error():
    messages = [HumanMessage("aç"), AIMessage("", tool_calls=[{"id": "b1", "name": "browser_snapshot", "args": {}}],
                                              id="ab"),
                ToolMessage("SAYFA" * 2000, tool_call_id="b1", name="browser_snapshot", id="tb"), *_ran("C" * 50)[1:]]
    short = clear_tool_results(messages, target=0)
    assert [m.tool_call_id for m in short] == ["b1"] and short[0].content == PAGE_CLEARED
    state = {"messages": [short[0] if m.id == "tb" else m for m in messages], RESULTS_KEY: {}}
    assert read_result(state, "b1") == (BROWSER_REF, False)


async def test_clearing_runs_before_summary_so_read_value_stays_and_no_summary_in_run():
    """BGD sürüm 5, gerçek koşu (InMemorySaver): durum eşiğe ulaşınca eski çıktılar durumda yer tutucuya çevrilir,
    özet koşu içinde tetiklenmez; temizlenen `c1` aynen okunur; checkpoint'teki ileti kimliği ve adı korunur."""
    saver, config = InMemorySaver(), {"configurable": {"thread_id": "temiz"}}
    texts = {k: k.upper() * 3000 for k in ("a", "b", "c")}
    gw = Gateway(_calls(("c1", "ara", {"q": "a"})), _calls(("c2", "ara", {"q": "b"})),
                 _calls(("c3", "ara", {"q": "c"})), _read("r1", "c1"))
    model = GatewayChatModel(gateway=gw, caller=CALLER, model_name="hisar-x")
    threshold, keep = 1500, summary_keep_tokens(1500, 40, 200)
    summary = context_summary(model, trigger_tokens=threshold, room=20000, keep_tokens=keep, summary_tokens=200)
    agent = _agent(gw, _outputs(**texts), summary=summary, saver=saver, clearing=ResultClearing(threshold, keep),
                   artifacts=True)
    out = await agent.ainvoke({"messages": [HumanMessage("ara")]}, config=config)
    assert all(any(m["role"] == "system" for m in b["messages"]) for b in gw.bodies)   # özet isteği yok
    first = next(m for m in out["messages"] if isinstance(m, ToolMessage) and m.tool_call_id == "c1")
    assert first.content == compacted("c1", "ara", 3000) and first.name == "ara"       # durumda, temizlenmiş
    history = [s async for s in agent.aget_state_history(config)]                      # yeniden eskiye
    original = next(m for s in reversed(history) for m in s.values.get("messages", [])
                    if isinstance(m, ToolMessage) and m.tool_call_id == "c1")          # temizlemeden önceki ileti
    assert original.content == texts["a"] and original.artifact == {"q": "a"}
    stored = (await saver.aget_tuple(config)).checkpoint["channel_values"]["messages"]
    kept = [m for m in stored if isinstance(m, ToolMessage) and m.tool_call_id == "c1"]
    assert len(kept) == 1 and kept[0].id == original.id and kept[0].artifact == original.artifact   # yerinde
    assert kept[0].content == compacted("c1", "ara", 3000)
    read = next(m for m in out["messages"] if isinstance(m, ToolMessage) and m.tool_call_id == "r1")
    assert read.content == texts["a"]
    assert _tool_texts(gw.bodies[-1])[-1] == texts["a"]                                 # model aynen gördü


async def test_engine_adds_clearing_only_with_read_tool_and_summary(monkeypatch):
    """Teslim notu 1 (tasarım-5): temizleme yalnızca kopya (okuma aracı) ve özet varken; araçsız koşuda ve eşik 0'da
    yok (kopyasız temizleme geri dönüşsüz olurdu)."""
    from modules.harness.services import run_graph
    built = []
    original = run_graph.build_agent

    def capture(*args, **kwargs):
        built.append(args[3])
        return original(*args, **kwargs)
    monkeypatch.setattr(run_graph, "build_agent", capture)
    general = StoredAssistant("hesap", "Hesap", Definition("medium", "Sen hesap asistanısın.", ("calculate",), 0.1), ())
    bare = StoredAssistant("sohbet", "Sohbet", Definition("medium", "Sen sohbet asistanısın.", (), 0.1), ())
    for assistant, slug, limits, expected in ((general, "hesap", Limits(), True), (bare, "sohbet", Limits(), False),
                                              (general, "hesap", Limits(context_summary_trigger_pct=0), False)):
        built.clear()
        await runner(ScriptedModel(answer("tamam")), limits=limits, store=Store(assistant)).handle(
            RUNNER_CALLER, body(model=f"assistant:{slug}"))
        layers = built[0]
        assert any(isinstance(layer, ResultClearing) for layer in layers) is expected
        if expected:
            kinds = [type(layer).__name__ for layer in layers]
            assert kinds.index("ToolResultStore") < kinds.index("ResultClearing") < kinds.index(
                "SummarizationMiddleware")
