"""Düz model geçişinde cevaptaki araç argümanı (KS adım 13b, TL yama izni
`docs/denetim/2026-12-09-yama-izni-ks-arac-argumani.md`): akışsızda `tool_calls[*].function.arguments` maskelenir;
akışta araç parçaları argüman tamamlanana kadar bekletilip maskeli tek olayda iletilir, metin beklemez; ENGEL'de akış
ortası `Content blocked` çerçevesi; araçsız akışın baytları aynen; kurallar yalnızca araç tanımlı istekte istenir."""
import json
from pathlib import Path

import httpx
import pytest

from hisar_core.errors import AppError
from modules.harness.adapters.litellm import LiteLLMGateway
from modules.harness.services.chat_service import ChatService
from tests.modules.harness.test_agent_runner import CALLER
from tests.modules.harness.test_guard_args import TCKN, FakeRules

MARK = "YAMA(TL izni: docs/denetim/2026-12-09-yama-izni-ks-arac-argumani.md)"
TOOLS = [{"type": "function", "function": {"name": "kayit", "parameters": {"type": "object"}}}]
BASE = {"id": "c1", "created": 1, "model": "m", "object": "chat.completion.chunk"}


def ev(payload: dict) -> bytes:
    return b"data: " + json.dumps(payload).encode() + b"\n\n"


def text(t: str) -> bytes:
    return ev({**BASE, "choices": [{"index": 0, "delta": {"content": t}}]})


def tool(part: dict, index: int = 0) -> bytes:
    return ev({**BASE, "choices": [{"index": 0, "delta": {"tool_calls": [{"index": index, **part}]}}]})


FINISH = ev({**BASE, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]})
DONE = b"data: [DONE]\n\n"


class _Limits:
    async def get(self, tenant_id, limit):
        return 100_000


class Upstream(httpx.AsyncByteStream):
    """Olay olay verir; kaç olay okunduğunu sayar (metnin beklemediğini sırayla göstermek için)."""

    def __init__(self, parts: list[bytes]) -> None:
        self.parts, self.read = parts, 0

    async def __aiter__(self):
        for part in self.parts:
            self.read += 1
            yield part


def service(rules: FakeRules | None, *, stream: list[bytes] | None = None, message: dict | None = None):
    upstream = Upstream(stream or [])

    def answer(request: httpx.Request) -> httpx.Response:
        if stream is not None:
            return httpx.Response(200, headers={"content-type": "text/event-stream"}, stream=upstream)
        return httpx.Response(200, json={"choices": [{"index": 0, "message": message, "finish_reason": "tool_calls"}]})
    client = httpx.AsyncClient(transport=httpx.MockTransport(answer), base_url="http://litellm")
    return ChatService(LiteLLMGateway(client), _Limits(), guard_rules=rules), upstream


def req(stream: bool, tools: list | None = TOOLS) -> dict:
    return {"model": "m", "stream": stream, "messages": [{"role": "user", "content": "kaydet"}]} | (
        {"tools": tools} if tools else {})


def frames(data: bytes) -> list:
    out = []
    for event in data.split(b"\n\n"):
        if event.startswith(b"data: "):
            body = event[6:]
            out.append("[DONE]" if body == b"[DONE]" else json.loads(body))
    return out


def _call(args: str, cid: str = "call_1") -> dict:
    return {"id": cid, "type": "function", "function": {"name": "kayit", "arguments": args}}


async def test_non_streaming_arguments_are_masked():
    svc, _ = service(FakeRules(), message={"role": "assistant", "content": None,
                                           "tool_calls": [_call(json.dumps({"tckn": TCKN, "n": 1}))]})
    out = await svc.run(CALLER, req(False))
    args = out.body["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"]
    assert json.loads(args) == {"tckn": "[TCKN_REDACTED]", "n": 1}


async def test_non_streaming_block_is_content_blocked():
    svc, _ = service(FakeRules(), message={"role": "assistant", "content": None,
                                           "tool_calls": [_call('{"not": "kartal"}')]})
    with pytest.raises(AppError) as e:
        await svc.run(CALLER, req(False))
    assert e.value.code == "content_blocked" and e.value.details == [{"field": "rule", "issue": "word"}]


async def test_streamed_tool_call_is_held_masked_and_sent_once_while_text_flows():
    args = json.dumps({"tckn": TCKN})
    parts = [text("Kaydediyorum. "), tool({"id": "call_1", "type": "function",
                                          "function": {"name": "kayit", "arguments": ""}}),
             tool({"function": {"arguments": args[:9]}}), tool({"function": {"arguments": args[9:]}}), FINISH, DONE]
    svc, upstream = service(FakeRules(), stream=parts)
    out = await svc.run(CALLER, req(True))
    chunks = []
    async for chunk in out.chunks:
        if not chunks:
            assert upstream.read == 1 and chunk == parts[0]          # metin parçası beklemeden, aynen
        chunks.append(chunk)
    got = frames(b"".join(chunks))
    assert got[0]["choices"][0]["delta"] == {"content": "Kaydediyorum. "}
    calls = [f for f in got if f != "[DONE]" and f["choices"] and f["choices"][0]["delta"].get("tool_calls")]
    assert len(calls) == 1
    call = calls[0]["choices"][0]["delta"]["tool_calls"]
    assert call == [{"index": 0, "id": "call_1", "type": "function",
                     "function": {"name": "kayit", "arguments": json.dumps({"tckn": "[TCKN_REDACTED]"},
                                                                           ensure_ascii=False)}}]
    assert {k: calls[0][k] for k in BASE} == BASE
    assert got[-2]["choices"][0]["finish_reason"] == "tool_calls" and got[-1] == "[DONE]"


async def test_two_parallel_calls_in_one_event():
    parts = [tool({"id": "a", "type": "function", "function": {"name": "kayit", "arguments": '{"x": "1"}'}}, 0),
             tool({"id": "b", "type": "function", "function": {"name": "kayit",
                                                               "arguments": json.dumps({"t": TCKN})}}, 1),
             FINISH, DONE]
    svc, _ = service(FakeRules(), stream=parts)
    out = await svc.run(CALLER, req(True))
    got = frames(b"".join([c async for c in out.chunks]))
    calls = got[0]["choices"][0]["delta"]["tool_calls"]
    assert [(c["index"], c["id"], json.loads(c["function"]["arguments"])) for c in calls] == [
        (0, "a", {"x": "1"}), (1, "b", {"t": "[TCKN_REDACTED]"})]


async def test_block_ends_the_stream_with_an_error_frame():
    parts = [text("Bir saniye. "), tool({"id": "c", "type": "function",
                                        "function": {"name": "kayit", "arguments": '{"not": "kartal"}'}}),
             FINISH, DONE]
    svc, _ = service(FakeRules(), stream=parts)
    out = await svc.run(CALLER, req(True))
    got = frames(b"".join([c async for c in out.chunks]))
    assert got[0]["choices"][0]["delta"] == {"content": "Bir saniye. "}
    assert got[1:] == [{"error": {"message": "Content blocked: word", "type": "None", "param": "None",
                                  "code": "400"}}]


async def test_toolless_stream_bytes_are_unchanged_and_rules_are_not_asked_without_tools():
    parts = [text("Mer"), text("haba. "),
             ev({**BASE, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}), DONE]
    rules = FakeRules()
    svc, _ = service(rules, stream=parts)
    out = await svc.run(CALLER, req(True))                          # araç tanımlı, cevap araçsız
    assert b"".join([c async for c in out.chunks]) == b"".join(parts)
    svc, _ = service(rules := FakeRules(), stream=parts)
    out = await svc.run(CALLER, req(True, tools=None))
    assert b"".join([c async for c in out.chunks]) == b"".join(parts) and rules.asked == []


@pytest.mark.parametrize("failure", [{"fail": True}, {"unsigned": True}])
async def test_rules_unavailable_passes_raw_arguments(caplog, failure):
    """K3: kurallar alınamazsa (servis ya da kasa imzası) denetimsiz sürer, uyarı."""
    raw = json.dumps({"tckn": TCKN})
    svc, _ = service(FakeRules(**failure), message={"role": "assistant", "content": None, "tool_calls": [_call(raw)]})
    out = await svc.run(CALLER, req(False))
    assert out.body["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] == raw
    assert "guard.rules_unavailable" in [r.message for r in caplog.records]
    assert FakeRules().asked == [] and (CALLER.tenant_id, None, True) in svc._guard_rules.asked


def test_patch_marker_in_both_files():
    root = Path(__file__).resolve().parents[3] / "modules" / "harness"
    for path in ("services/chat_service.py", "adapters/litellm.py"):
        assert MARK in (root / path).read_text(encoding="utf-8"), path


@pytest.mark.parametrize("legacy", [{"functions": [{"name": "kayit", "parameters": {}}]},
                                    {"function_call": "auto"}])
async def test_legacy_functions_fields_are_rejected(legacy):
    """Y1: eski `functions` / `function_call` alanları araç argümanı denetimini atlatamaz (`mcp` reddi emsali)."""
    svc, _ = service(FakeRules(), message={"role": "assistant", "content": "x"})
    with pytest.raises(AppError) as e:
        await svc.run(CALLER, req(False, tools=None) | legacy)
    assert (e.value.code, e.value.status) == ("validation_error", 422)


def choice_tool(choice: int, part: dict, index: int = 0) -> bytes:
    return ev({**BASE, "choices": [{"index": choice, "delta": {"tool_calls": [{"index": index, **part}]}}]})


async def test_two_choices_are_held_and_flushed_separately():
    """n=2: birikim (cevap, çağrı) anahtarıyla; her cevap kendi bitişinde ayrı olayla (`finish_reason: null`)."""
    tck = json.dumps({"t": TCKN})
    parts = [choice_tool(0, {"id": "a", "type": "function", "function": {"name": "kayit", "arguments": '{"x"'}}),
             choice_tool(1, {"id": "b", "type": "function", "function": {"name": "kayit", "arguments": tck[:5]}}),
             choice_tool(0, {"function": {"arguments": ': "1"}'}}), choice_tool(1, {"function": {"arguments": tck[5:]}}),
             ev({**BASE, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"},
                                     {"index": 1, "delta": {}, "finish_reason": "tool_calls"}]}), DONE]
    svc, _ = service(FakeRules(), stream=parts)
    out = await svc.run(CALLER, req(True) | {"n": 2})
    got = frames(b"".join([c async for c in out.chunks]))
    flushed = [f["choices"][0] for f in got[:2]]
    assert [(c["index"], c["finish_reason"], [(t["index"], t["id"], json.loads(t["function"]["arguments"]))
                                              for t in c["delta"]["tool_calls"]]) for c in flushed] == [
        (0, None, [(0, "a", {"x": "1"})]), (1, None, [(0, "b", {"t": "[TCKN_REDACTED]"})])]
    assert [c["finish_reason"] for c in got[2]["choices"]] == ["tool_calls"] * 2 and got[-1] == "[DONE]"


async def test_inner_stream_is_closed_on_block_and_on_client_disconnect():
    closed: list[bool] = []

    async def inner(parts):
        try:
            for p in parts:
                yield p
        finally:
            closed.append(True)

    from modules.harness.adapters.litellm import _guard_tool_calls
    from modules.harness.domain.guard_args import check_argument_text
    from tests.modules.harness.test_guard_args import snapshot

    def check(raw):
        return check_argument_text(raw, snapshot())
    blocked = [tool({"id": "c", "type": "function", "function": {"name": "kayit", "arguments": '{"n": "kartal"}'}}),
               FINISH, DONE, text("sonra")]
    [_ async for _ in _guard_tool_calls(inner(blocked), check)]
    assert closed == [True]
    gen = _guard_tool_calls(inner([text("a"), text("b")]), check)
    await anext(gen)
    await gen.aclose()                                              # istemci koptu
    assert closed == [True, True]
