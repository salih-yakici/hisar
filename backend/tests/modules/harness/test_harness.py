"""Harness (ADR-041): LangChain create_agent üzerinde GatewayChatModel + `turn_layers`.

Davranış eşdeğerliği test_agent_runner.py'de (değiştirilmeden geçer); burada çerçeveye özgü güvenceler:
çerçevenin araçları modele sızmaz, gövde biçimi aynı, akış birleşimi, ileti dönüşümleri.
"""
import json
import uuid

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from hisar_core.errors import AppError, Shared
from modules.guard.contract import GuardInputMode
from modules.harness.adapters.litellm import LiteLLMGateway
from modules.harness.domain.caller import CallerKey, GuardSelection
from modules.harness.services.gateway_model import GatewayChatModel, from_openai, to_langchain, to_openai
from modules.harness.services.harness import build_agent, hisar_tool, turn_layers, with_fallback
from tests.modules.harness.test_agent_runner import outage

CALLER = CallerKey(key="sk-acme", tenant_id=uuid.uuid4(), alias="acme")
SCHEMA = {"type": "function", "function": {"name": "calculate", "description": "Hesap",
                                           "parameters": {"type": "object",
                                                          "properties": {"expression": {"type": "string"}},
                                                          "required": ["expression"]}}}


class Gateway:
    outages = LiteLLMGateway.outages

    def __init__(self, *messages):
        self.script, self.bodies, self.guards = list(messages), [], []

    async def complete(self, caller, body):
        self.bodies.append((caller.key, body))
        self.guards.append(caller.guard)
        message = self.script.pop(0)
        if isinstance(message, Exception):
            raise message
        return {"choices": [{"message": message}],
                "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10}}

    async def stream_chat(self, caller, body):
        self.bodies.append((caller.key, body))
        message = self.script.pop(0)

        async def chunks():
            for word in (message.get("content") or "").split(" "):
                if word:
                    yield {"choices": [{"index": 0, "delta": {"content": word + " "}}]}
            for i, call in enumerate(message.get("tool_calls") or []):
                yield {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": i, **call}]}}]}
            yield {"choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7}}
        return chunks()


def _call(args):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": "calculate", "arguments": json.dumps(args)}}]}


def _agent(gateway, ran, max_turns=8, retries=0, fallback_gateway=None, events=None, caller=CALLER):
    model = GatewayChatModel(gateway=gateway, caller=caller, model_name="hisar-x", tags_metadata=["t:x"])

    def note(kind, data):
        if events is not None:
            events.append((kind, data.get("reason") or data.get("problem")))

    async def run_tool(name, args, call_id=""):
        ran.append((name, args))
        return "2"
    served = model if fallback_gateway is None else with_fallback(
        model, GatewayChatModel(gateway=fallback_gateway, caller=caller, model_name="hisar-yedek"), gateway.outages, note)
    return build_agent(served, [hisar_tool(SCHEMA, lambda args: run_tool("calculate", args))], "SİSTEM", turn_layers(
        allowed=["calculate"], max_turns=max_turns, retries=retries, on_event=note))


async def test_framework_tools_never_reach_model_and_body_shape_is_unchanged():
    gw, ran = Gateway(_call({"expression": "1+1"}), {"role": "assistant", "content": "2"}), []
    out = await _agent(gw, ran).ainvoke({"messages": [HumanMessage("1+1?")]})
    key, body = gw.bodies[0]
    assert key == "sk-acme"                                                      # ADR-009
    assert [t["function"]["name"] for t in body["tools"]] == ["calculate"]       # dosya sistemi / task / todo yok
    assert body["tools"][0] == SCHEMA                                            # şema aynen
    assert body["messages"][0] == {"role": "system", "content": "SİSTEM"}       # çerçevenin talimatı eklenmez
    assert body["model"] == "hisar-x" and body["metadata"] == {"tags": ["t:x"]}
    assert ran == [("calculate", {"expression": "1+1"})]                         # yürütme ToolNode'da
    assert [m["role"] for m in gw.bodies[1][1]["messages"]] == ["system", "user", "assistant", "tool"]
    assert out["messages"][-1].content == "2"


async def test_every_turn_tries_the_main_model_first_and_a_new_run_starts_fresh():
    """Ç3: tur sayısı grafiğin durumunda, aynı thread'in yeni koşusu sıfırdan başlar. Yedek kararı saklanmaz (AHD):
    kesinti geçince sonraki tur yine asıl modeldedir."""
    from langgraph.checkpoint.memory import InMemorySaver

    gw = Gateway(outage(), {"role": "assistant", "content": "Asıl"}, {"role": "assistant", "content": "Yeni"})
    fb = Gateway(_call({"expression": "1"}))
    agent = _agent(gw, [], fallback_gateway=fb)
    agent.checkpointer = InMemorySaver()
    config = {"configurable": {"thread_id": "t-1"}}
    out = await agent.ainvoke({"messages": [HumanMessage("x")]}, config)
    assert out["messages"][-1].content == "Asıl" and out["hisar_rounds"] == 1 and len(fb.bodies) == 1
    assert not {"hisar_fallback", "hisar_turn"} & set(out)
    out = await agent.ainvoke({"messages": [HumanMessage("y")]}, config)
    assert out["messages"][-1].content == "Yeni" and out["hisar_rounds"] == 0


async def test_turn_limit_forces_answer_without_tools():
    endless = [_call({"expression": str(i)}) for i in range(5)]
    gw, ran = Gateway(*endless), []
    out = await _agent(gw, ran, max_turns=2).ainvoke({"messages": [HumanMessage("x")]})
    assert len(ran) == 2 and "tools" not in gw.bodies[2][1]                     # 3. çağrı araçsız
    assert not out["messages"][-1].tool_calls


async def test_stream_assembles_text_tool_calls_and_usage():
    gw = Gateway({"role": "assistant", "content": "Merhaba dünya",
                  "tool_calls": [{"id": "c9", "type": "function",
                                  "function": {"name": "calculate", "arguments": '{"expression": "2"}'}}]})
    model = GatewayChatModel(gateway=gw, caller=CALLER, model_name="hisar-x")
    merged = None
    async for chunk in model.astream([HumanMessage("x")]):
        merged = chunk if merged is None else merged + chunk
    assert merged.content == "Merhaba dünya "
    assert merged.tool_calls == [{"name": "calculate", "args": {"expression": "2"}, "id": "c9", "type": "tool_call"}]
    assert merged.usage_metadata["total_tokens"] == 7


def test_message_conversions_round_trip():
    convo = [{"role": "user", "content": "soru"},
             {"role": "assistant", "content": "", "tool_calls": [
                 {"id": "a", "type": "function", "function": {"name": "f", "arguments": '{"q": "ş"}'}}]},
             {"role": "tool", "tool_call_id": "a", "content": "sonuç"}]
    lc = to_langchain(convo)
    assert [type(m) for m in lc] == [HumanMessage, AIMessage, ToolMessage]
    assert [to_openai(m) for m in lc] == [convo[0], {**convo[1], "tool_calls": [
        {"id": "a", "type": "function", "function": {"name": "f", "arguments": '{"q": "ş"}'}}]}, convo[2]]
    assert to_openai(SystemMessage("s")) == {"role": "system", "content": "s"}
    bad = from_openai({"content": None, "tool_calls": [{"function": {"name": "f", "arguments": "bozuk{"}}]})
    assert bad.tool_calls == [] and bad.invalid_tool_calls[0]["name"] == "f"     # ADR-050: sessizce {} olmaz


EMPTY = {"role": "assistant", "content": ""}


async def test_empty_answer_is_retried_with_the_same_body():
    """ADR-050, AHD: boş cevapta aynı istek değişmeden yeniden gider; modele not eklenmez."""
    gw, events = Gateway(EMPTY, {"role": "assistant", "content": "Cevap"}), []
    out = await _agent(gw, [], retries=2, events=events).ainvoke({"messages": [HumanMessage("soru")]})
    assert out["messages"][-1].content == "Cevap" and len(out["messages"]) == 2
    assert gw.bodies[0] == gw.bodies[1] and events == [("model", "empty"), ("retry", "empty"), ("model", None)]


async def test_invalid_tool_arguments_are_not_executed_but_retried():
    bad = {"role": "assistant", "content": None, "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": "calculate", "arguments": "{bozuk"}}]}
    gw, ran, events = Gateway(bad, _call({"expression": "1+1"}), {"role": "assistant", "content": "2"}), [], []
    out = await _agent(gw, ran, retries=1, events=events).ainvoke({"messages": [HumanMessage("1+1?")]})
    assert ran == [("calculate", {"expression": "1+1"})]                         # bozuk çağrı yürütülmedi
    assert ("retry", "invalid_args") in events and out["messages"][-1].content == "2"


@pytest.mark.parametrize("code", [Shared.GATEWAY_UNAVAILABLE, Shared.MODEL_TIMEOUT])
async def test_fallback_model_answers_an_outage_with_the_tools_bound(code):
    gw, fb = Gateway(outage(code), {"role": "assistant", "content": "bitti"}), Gateway(_call({"expression": "1"}))
    ran, events = [], []
    out = await _agent(gw, ran, fallback_gateway=fb, events=events).ainvoke({"messages": [HumanMessage("x")]})
    assert out["messages"][-1].content == "bitti" and ran == [("calculate", {"expression": "1"})]
    assert events[:2] == [("fallback", str(code)), ("model", None)]
    backup = fb.bodies[0][1]
    assert backup["tools"] == [SCHEMA] and backup["model"] == "hisar-yedek"


@pytest.mark.parametrize("error", [AppError("content_blocked", 400, "x"), AppError("rate_limited", 429, "x"),
                                   AppError("budget_exceeded", 402, "x"), AppError("context_too_long", 400, "x")],
                         ids=lambda e: e.code)
async def test_other_errors_are_raised_after_one_call(error):
    """Koruma engeli, sınır, bütçe ve uzun bağlam yeniden denenmez, yedeğe geçilmez."""
    gw, fb, events = Gateway(error), Gateway(), []
    with pytest.raises(AppError) as e:
        await _agent(gw, [], retries=2, fallback_gateway=fb, events=events).ainvoke({"messages": [HumanMessage("x")]})
    assert e.value is error and len(gw.bodies) == 1 and fb.bodies == [] and events == []


async def test_empty_answers_never_use_the_fallback():
    gw, fb = Gateway(EMPTY, EMPTY), Gateway()
    out = await _agent(gw, [], retries=1, fallback_gateway=fb).ainvoke({"messages": [HumanMessage("x")]})
    assert out["messages"][-1].content == "" and fb.bodies == []


async def test_broken_call_with_text_is_not_an_answer_when_attempts_run_out():
    """Yarım metin cevap sayılmaz; sağlam denemede yalnız onun metni kalır."""
    half = {"role": "assistant", "content": "Bakıyo", "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": "calculate", "arguments": "{bozuk"}}]}
    out = await _agent(Gateway(half, half), [], retries=1).ainvoke({"messages": [HumanMessage("x")]})
    assert out["messages"][-1].content == "" and not out["messages"][-1].invalid_tool_calls
    out = await _agent(Gateway(half, {"role": "assistant", "content": "Tamam"}), [], retries=1).ainvoke(
        {"messages": [HumanMessage("x")]})
    assert [m.content for m in out["messages"]] == ["x", "Tamam"]


async def test_exhausted_empty_answer_is_left_empty_for_the_caller():
    gw = Gateway(EMPTY, EMPTY, EMPTY)
    out = await _agent(gw, [], retries=2).ainvoke({"messages": [HumanMessage("x")]})
    assert out["messages"][-1].content == "" and len(gw.bodies) == 3


async def test_context_budget_runs_inside_framework_context_editing():
    """H20 adım 4: eski araç çıktısı ContextEditingMiddleware içinde (BudgetEdit) yer tutucuya; son çıktı korunur."""
    from modules.harness.domain.context import compacted
    from modules.harness.services.harness import context_budget

    gw = Gateway(_call({"expression": "1"}), {"role": "assistant", "content": None, "tool_calls": [
        {"id": "c2", "type": "function", "function": {"name": "calculate", "arguments": '{"expression": "2"}'}}]},
        {"role": "assistant", "content": "bitti"})
    model = GatewayChatModel(gateway=gw, caller=CALLER, model_name="hisar-x")
    seen: list[int] = []
    middleware = turn_layers(allowed=["calculate"], max_turns=8)

    async def big(args):
        return "x" * 6000                                     # ~2000 token
    agent = build_agent(model, [hisar_tool(SCHEMA, big)], "S", [*middleware, context_budget(3000, seen.append)])
    out = await agent.ainvoke({"messages": [HumanMessage("hesapla")]})
    third = gw.bodies[2][1]["messages"]
    tools = [m["content"] for m in third if m["role"] == "tool"]
    assert tools == [compacted("c1", "calculate", 6000), "x" * 6000] and out["messages"][-1].content == "bitti"
    assert max(seen) <= 3000
    assert [m.content for m in out["messages"] if m.type == "tool"] == ["x" * 6000] * 2   # durum değişmez


async def test_no_time_note_in_any_call_including_the_tool_round():
    """KSD2 K4: saat notu kalktı; hiçbir model çağrısında (araç turu dahil) `Şu an:` ya da `[Sistem notu` yok, istek
    soruyla (ilk tur) ya da araç sonucuyla biter. Saat `current_time` aracıyla gelir (`test_clock_tool`)."""
    gw = Gateway(_call({"expression": "1"}), {"role": "assistant", "content": "bitti"})
    model = GatewayChatModel(gateway=gw, caller=CALLER, model_name="hisar-x")
    middleware = turn_layers(allowed=["calculate"], max_turns=8)

    async def tool(args):
        return "1"
    agent = build_agent(model, [hisar_tool(SCHEMA, tool)], "S", middleware)
    out = await agent.ainvoke({"messages": [HumanMessage("hesapla")]})
    first, second = gw.bodies[0][1]["messages"], gw.bodies[1][1]["messages"]
    assert first == [{"role": "system", "content": "S"}, {"role": "user", "content": "hesapla"}]
    assert [m["role"] for m in second] == ["system", "user", "assistant", "tool"]
    assert not any("Şu an:" in str(m.get("content")) or "Sistem notu" in str(m.get("content"))
                   for body in gw.bodies for m in body[1]["messages"])
    assert not any("Sistem notu" in str(m.content) for m in out["messages"])


async def test_recursion_limit_covers_a_long_run_with_per_tool_limits():
    """Araç başına sınır katmanı araç sayısı kadar düğüm ekler; adım sınırı tur sınırından önce kesmez."""
    from langchain.agents.middleware import ToolCallLimitMiddleware
    from langgraph.errors import GraphRecursionError

    from modules.harness.services.run_layers import recursion_limit

    def long_run():
        gw = Gateway(*[_call({"expression": "1"}) for _ in range(16)], {"role": "assistant", "content": "bitti"})
        model = GatewayChatModel(gateway=gw, caller=CALLER, model_name="hisar-x")

        async def calc(args):
            return "1"
        layers = [*turn_layers(allowed=["calculate"], max_turns=30),
                  *[ToolCallLimitMiddleware(tool_name=f"t{i}", run_limit=6) for i in range(30)]]
        return build_agent(model, [hisar_tool(SCHEMA, calc)], "S", layers)

    question = {"messages": [HumanMessage("hesapla")]}
    agent = long_run()
    out = await agent.ainvoke(question, {"recursion_limit": recursion_limit(agent, 30)})
    assert out["messages"][-1].content == "bitti"
    try:                                                 # eski sabit formül (10 × (tur + 2)) bu koşuyu keserdi
        await long_run().ainvoke(question, {"recursion_limit": 10 * 32})
    except GraphRecursionError:
        return
    raise AssertionError("eski formül koşuyu kesmeliydi")


GUARDED = CallerKey(key="sk-acme", tenant_id=CALLER.tenant_id, alias="acme", guard=GuardSelection())
JUDGE, SKIP = GuardSelection(input=GuardInputMode.JUDGE), GuardSelection()


async def test_first_round_judges_input_in_every_attempt_and_tool_round_skips():
    """KSD K2: yeni girdinin ilk turunda bütün denemeler (yeniden deneme ve yedek model) `judge` — geçici hata yargıyı
    atlatmaz; araç sonrası tur `skip`. Ayar gövdeye yazılmaz (model_settings → çağıranın koruma seçimi)."""
    gw = Gateway(EMPTY, outage(), outage())
    fb = Gateway(_call({"expression": "1"}), {"role": "assistant", "content": "bitti"})
    out = await _agent(gw, [], retries=1, fallback_gateway=fb, caller=GUARDED).ainvoke(
        {"messages": [HumanMessage("x")]})
    assert out["messages"][-1].content == "bitti"
    assert gw.guards == [JUDGE, JUDGE, SKIP] and fb.guards == [JUDGE, SKIP]
    assert not any("hisar_guard_input" in json.dumps(b) for _, b in gw.bodies + fb.bodies)


async def test_toolless_last_call_judges_in_the_fallback_too():
    """Araçsız çağrı `bind` yolundan gider; koruma kipi yedeğe yine ulaşır."""
    gw, fb = Gateway(outage()), Gateway({"role": "assistant", "content": "bitti"})
    await _agent(gw, [], max_turns=0, fallback_gateway=fb, caller=GUARDED).ainvoke({"messages": [HumanMessage("x")]})
    assert gw.guards == [JUDGE] == fb.guards and "tools" not in fb.bodies[0][1]


async def test_tool_round_in_the_request_means_skip_and_plain_caller_stays_without_selection():
    """İstekte (son kullanıcı iletisinden sonra) modelin araç turu varsa ilk tur değildir → `skip`; koruma seçimi
    olmayan çağıran (düz model) seçimsiz kalır."""
    gw = Gateway({"role": "assistant", "content": "tamam"})
    history = [HumanMessage("x"), AIMessage("", tool_calls=[{"id": "c0", "name": "calculate", "args": {}}]),
               ToolMessage("1", tool_call_id="c0")]
    await _agent(gw, [], caller=GUARDED).ainvoke({"messages": history})
    assert gw.guards == [SKIP]
    plain = Gateway({"role": "assistant", "content": "tamam"})
    await _agent(plain, []).ainvoke({"messages": [HumanMessage("x")]})
    assert plain.guards == [None]
