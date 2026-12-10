"""Harness (ADR-041): LangChain create_agent üzerinde GatewayChatModel + HisarMiddleware.

Davranış eşdeğerliği test_agent_runner.py'de (değiştirilmeden geçer); burada çerçeveye özgü güvenceler:
çerçevenin araçları modele sızmaz, gövde biçimi aynı, akış birleşimi, ileti dönüşümleri.
"""
import json
import uuid

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from modules.guard.contract import GuardInputMode
from modules.harness.domain.caller import CallerKey, GuardSelection
from modules.harness.services.gateway_model import GatewayChatModel, from_openai, to_langchain, to_openai
from modules.harness.services.harness import HisarMiddleware, build_agent, hisar_tool

CALLER = CallerKey(key="sk-acme", tenant_id=uuid.uuid4(), alias="acme")
SCHEMA = {"type": "function", "function": {"name": "calculate", "description": "Hesap",
                                           "parameters": {"type": "object",
                                                          "properties": {"expression": {"type": "string"}},
                                                          "required": ["expression"]}}}


class Gateway:
    def __init__(self, *messages):
        self.script, self.bodies, self.guards = list(messages), [], []

    async def complete(self, caller, body):
        self.bodies.append((caller.key, body))
        self.guards.append(caller.guard)
        return {"choices": [{"message": self.script.pop(0)}],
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


def _agent(gateway, ran, max_turns=8, retries=0, fallback_gateway=None, events=None, now=None, caller=CALLER):
    model = GatewayChatModel(gateway=gateway, caller=caller, model_name="hisar-x", tags_metadata=["t:x"])
    fallback = (GatewayChatModel(gateway=fallback_gateway, caller=caller, model_name="hisar-yedek")
                if fallback_gateway is not None else None)

    async def run_tool(name, args, call_id=""):
        ran.append((name, args))
        return "2"
    middleware = HisarMiddleware(allowed=["calculate"], max_turns=max_turns, on_response=lambda m: None, retries=retries, fallback=fallback,
                                 on_event=lambda kind, data: (events if events is not None else []).append(
                                     (kind, data.get("reason") or data.get("problem"))), now=now)
    return build_agent(model, [hisar_tool(SCHEMA, lambda args: run_tool("calculate", args))], "SİSTEM", middleware)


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


async def test_run_state_is_in_graph_state_and_a_new_run_in_the_thread_starts_fresh():
    """Ç3, DZ3 A4: yedek kararı ve tur sayısı grafiğin durumunda (son durumda okunur); aynı thread'in yeni koşusu
    `before_agent`'ta sıfırdan başlar (önceki koşunun yedek kararı taşınmaz)."""
    from langgraph.checkpoint.memory import InMemorySaver

    gw = Gateway(EMPTY, {"role": "assistant", "content": "Asıl"})
    fb = Gateway({"role": "assistant", "content": "Yedekten"})
    model = GatewayChatModel(gateway=gw, caller=CALLER, model_name="hisar-x")
    backup = GatewayChatModel(gateway=fb, caller=CALLER, model_name="hisar-yedek")
    agent = build_agent(model, [], "SİSTEM", HisarMiddleware(allowed=[], max_turns=8, on_response=lambda m: None,
                                                              fallback=backup), checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "t-1"}}
    out = await agent.ainvoke({"messages": [HumanMessage("x")]}, config)
    assert out["messages"][-1].content == "Yedekten" and out["hisar_fallback"] is True and out["hisar_rounds"] == 0
    out = await agent.ainvoke({"messages": [HumanMessage("y")]}, config)
    assert out["messages"][-1].content == "Asıl" and out["hisar_fallback"] is False      # yeni koşu: asıl model
    assert len(fb.bodies) == 1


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


async def test_empty_answer_is_retried_with_a_hint():
    """ADR-050: boş cevap aynı turda düzeltme ipucuyla yeniden istenir; ipucu kalıcı geçmişe girmez. KSD A: saat notu
    ve ipucu sorunun hemen önünde (`[…, not, ipucu, soru]`); koruma son kullanıcı iletisi olarak soruyu görür."""
    from datetime import UTC, datetime

    gw, ran, events = Gateway(EMPTY, {"role": "assistant", "content": "Cevap"}), [], []
    out = await _agent(gw, ran, retries=2, events=events, now=lambda: datetime(2026, 11, 1, 14, 5, tzinfo=UTC)).ainvoke(
        {"messages": [HumanMessage("soru")]})
    assert out["messages"][-1].content == "Cevap"
    retried = gw.bodies[1][1]["messages"]
    assert retried[-1] == {"role": "user", "content": "soru"}
    assert "boştu" in retried[-2]["content"] and "14:05" in retried[-3]["content"]
    assert ("retry", "empty") in events
    assert not any("boştu" in str(m.content) for m in out["messages"])


async def test_invalid_tool_arguments_are_not_executed_but_retried():
    bad = {"role": "assistant", "content": None, "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": "calculate", "arguments": "{bozuk"}}]}
    gw, ran, events = Gateway(bad, _call({"expression": "1+1"}), {"role": "assistant", "content": "2"}), [], []
    out = await _agent(gw, ran, retries=1, events=events).ainvoke({"messages": [HumanMessage("1+1?")]})
    assert ran == [("calculate", {"expression": "1+1"})]                         # bozuk çağrı yürütülmedi
    assert ("retry", "invalid_args") in events and out["messages"][-1].content == "2"


async def test_fallback_model_after_retries_and_on_gateway_error():
    gw, fb, events = Gateway(EMPTY, EMPTY), Gateway({"role": "assistant", "content": "Yedekten"}), []
    out = await _agent(gw, [], retries=1, fallback_gateway=fb, events=events).ainvoke(
        {"messages": [HumanMessage("x")]})
    assert out["messages"][-1].content == "Yedekten" and fb.bodies[0][1]["model"] == "hisar-yedek"
    assert ("fallback", "empty") in events

    class Down(Gateway):
        async def complete(self, caller, body):
            from hisar_core.errors import AppError
            raise AppError("gateway_unavailable", 502, "x")
    fb2, events2 = Gateway({"role": "assistant", "content": "Yedek"}), []
    out = await _agent(Down(), [], fallback_gateway=fb2, events=events2).ainvoke({"messages": [HumanMessage("x")]})
    assert out["messages"][-1].content == "Yedek" and ("fallback", "gateway_unavailable") in events2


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
    middleware = HisarMiddleware(allowed=["calculate"], max_turns=8, on_response=lambda m: None)

    async def big(args):
        return "x" * 6000                                     # ~2000 token
    agent = build_agent(model, [hisar_tool(SCHEMA, big)], "S", [middleware, context_budget(3000, seen.append)])
    out = await agent.ainvoke({"messages": [HumanMessage("hesapla")]})
    third = gw.bodies[2][1]["messages"]
    tools = [m["content"] for m in third if m["role"] == "tool"]
    assert tools == [compacted("c1", "calculate", 6000), "x" * 6000] and out["messages"][-1].content == "bitti"
    assert max(seen) <= 3000
    assert [m.content for m in out["messages"] if m.type == "tool"] == ["x" * 6000] * 2   # durum değişmez


async def test_time_note_goes_right_before_the_question_each_call_and_stays_out_of_state():
    """KSD A: saat notu her çağrıda (araç turu dahil) son kullanıcı iletisinin hemen önünde; koruma son kullanıcı
    iletisi olarak soruyu yargılar, araç turu araçla biter. Sonraki çağrıda eski saat kalmaz, duruma yazılmaz."""
    from datetime import UTC, datetime

    gw = Gateway(_call({"expression": "1"}), {"role": "assistant", "content": "bitti"})
    model = GatewayChatModel(gateway=gw, caller=CALLER, model_name="hisar-x")
    times = iter([datetime(2026, 11, 1, 14, 5, tzinfo=UTC), datetime(2026, 11, 1, 14, 6, tzinfo=UTC)])
    middleware = HisarMiddleware(allowed=["calculate"], max_turns=8, on_response=lambda m: None, now=lambda: next(times))

    async def tool(args):
        return "1"
    agent = build_agent(model, [hisar_tool(SCHEMA, tool)], "S", middleware)
    out = await agent.ainvoke({"messages": [HumanMessage("hesapla")]})
    first, second = gw.bodies[0][1]["messages"], gw.bodies[1][1]["messages"]
    assert [m["role"] for m in first] == ["system", "user", "user"] and first[-1]["content"] == "hesapla"
    assert "14:05" in first[-2]["content"]
    assert [m["role"] for m in second] == ["system", "user", "user", "assistant", "tool"]
    assert "14:06" in second[1]["content"] and second[2]["content"] == "hesapla"
    assert not any("14:05" in str(m.get("content")) for m in second)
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
        layers = [HisarMiddleware(allowed=["calculate"], max_turns=30, on_response=lambda m: None),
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
    gw, fb = Gateway(EMPTY, EMPTY), Gateway(_call({"expression": "1"}), {"role": "assistant", "content": "bitti"})
    out = await _agent(gw, [], retries=1, fallback_gateway=fb, caller=GUARDED).ainvoke(
        {"messages": [HumanMessage("x")]})
    assert out["messages"][-1].content == "bitti"
    assert gw.guards == [JUDGE, JUDGE] and fb.guards == [JUDGE, SKIP]
    assert not any("hisar_guard_input" in json.dumps(b) for _, b in gw.bodies + fb.bodies)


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
