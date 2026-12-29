"""agent-service istemcileri: asistan koşusu (`Runs` sözleşmesi → portal sohbet tipleri) ve düz model (OpenAI uyumlu
uç). `Runs`'ın tel biçimi kendi sözleşme testinde (tests/contracts/harness/)."""
import json
import uuid

import httpx
import pytest
from langgraph_sdk.schema import StreamPart

from hisar_core.errors import AppError
from modules.conversations.adapters.agent_client import AgentModelChatClient, AgentServiceClient
from modules.conversations.contract import ChatAnswer, ChatDelta, ChatMessage, ChatProgress, ChatQueued, ChatStatus
from modules.harness.adapters.http_runs import agent_error

C, D = uuid.uuid4(), uuid.uuid4()
MSGS = [ChatMessage("user", "izin?")]
VALUES = {"messages": [{"type": "ai", "content": "On dört gün [1]"}], "usage": {"prompt_tokens": 5,
                                                                              "completion_tokens": 3},
          "hisar": {"sources": [{"n": 1, "document_id": str(D), "filename": "a.pdf", "heading_path": ["B"],
                                 "page_from": 2}],
                    "steps": [{"tool": "calculate", "arguments": {"expression": "1+1"}, "ok": True}]}}


class StubRuns:
    def __init__(self, values=VALUES, parts=None, error=None):
        self.values, self.parts, self.error, self.calls = values, parts, error, []

    async def wait(self, key, assistant_id, messages, context, command=None):
        self.calls.append((key, assistant_id, messages, context, command))
        if self.error:
            raise self.error
        return self.values

    async def stream(self, key, assistant_id, messages, context, command=None):
        self.calls.append((key, assistant_id, messages, context, command))
        if self.error:
            raise self.error
        for p in self.parts or ():
            yield p


async def test_ask_passes_key_context_and_maps_values():
    runs = StubRuns()
    out = await AgentServiceClient(runs).ask("sk-chat", "assistant:dokuman", MSGS, {"collection_ids": [str(C)]})
    assert runs.calls == [("sk-chat", "assistant:dokuman", [{"role": "user", "content": "izin?"}],
                           {"collection_ids": [str(C)]}, None)]
    assert out.answer == "On dört gün [1]" and out.sources[0].document_id == D and out.steps[0].tool == "calculate"
    assert (out.usage.prompt_tokens, out.usage.completion_tokens) == (5, 3)


async def test_approval_decision_becomes_resume_command():
    runs = StubRuns()
    await AgentServiceClient(runs).ask("sk", "assistant:x", MSGS, {"hisar_action": {"id": "a-1", "decision": "approve"},
                                                                    "hisar_workspace": "w"})
    _, _, _, context, command = runs.calls[0]
    assert context == {"hisar_workspace": "w"} and command == {"resume": {"action_id": "a-1", "decision": "approve"}}


@pytest.mark.parametrize("status,code,expected", [
    (401, "missing_api_key", "invalid_api_key"), (429, "agent_busy", "agent_busy"),
    (429, "quota_exceeded", "rate_limited"), (502, "gateway_unavailable", "assistant_unavailable"),
    (404, "assistant_not_found", "assistant_unavailable"), (502, "assistant_unavailable", "assistant_unavailable"),
    (400, "content_blocked", "content_blocked")])
async def test_error_mapping(status, code, expected):
    client = AgentServiceClient(StubRuns(error=AppError(code, status, "x")))
    for call in (lambda: client.ask("sk", "assistant:x", MSGS, {}),
                 lambda: _drain(client.stream("sk", "assistant:x", MSGS, {}))):
        with pytest.raises(AppError) as e:
            await call()
        assert e.value.code == expected


RULE = {"field": "rule", "issue": "X"}


@pytest.mark.parametrize("stream", [False, True], ids=["akissiz", "akisli"])
@pytest.mark.parametrize("issue", ["done", "no_reply"])
@pytest.mark.parametrize("status,code,expected", [
    (500, "internal_error", "assistant_unavailable"), (502, "empty_answer", "assistant_unavailable"),
    (502, "gateway_unavailable", "assistant_unavailable"), (429, "quota_exceeded", "rate_limited")])
async def test_changed_code_keeps_only_the_write_row(status, code, expected, issue, stream):
    """CY2 Y7: kod portal koduna dönse de yazmanın sonucu ve yinelememe bilgisi kalır; öteki ayrıntı düşer."""
    write = {"field": "write", "issue": issue}
    e = await _failure(status, code, [RULE, write], stream=stream)
    assert (e.code, e.details, e.no_retry) == (expected, [write], True)


@pytest.mark.parametrize("stream", [False, True], ids=["akissiz", "akisli"])
@pytest.mark.parametrize("details", [None, [], [RULE], [{"field": "write", "issue": "başka"}], [{"field": "write"}],
                                     [{"field": "write", "issue": ["done"]}], "write"])
async def test_changed_code_without_a_known_write_outcome_has_no_details(details, stream):
    for status, code in ((500, "internal_error"), (429, "quota_exceeded")):
        e = await _failure(status, code, details, stream=stream)
        assert (e.details, e.no_retry) == ([], False)


async def test_kept_code_with_a_write_row_is_not_retried():
    write = {"field": "write", "issue": "done"}
    for stream in (False, True):
        e = await _failure(400, "content_blocked", [RULE, write], stream=stream)
        assert (e.code, e.details, e.no_retry) == ("content_blocked", [RULE, write], True)


async def _failure(status, code, details, *, stream) -> AppError:
    """agent-service'in hatası: akışsızda HTTP gövdesi (`agent_error`), akışta `error` parçası."""
    if stream:
        runs = StubRuns(parts=[StreamPart("error", {"error": code, "message": "x", "details": details})])
        call = _drain(AgentServiceClient(runs).stream("sk", "assistant:x", MSGS, {}))
    else:
        body = {"error": {"code": code, "message": "x", "details": details}}
        call = AgentServiceClient(StubRuns(error=agent_error(status, body))).ask("sk", "assistant:x", MSGS, {})
    with pytest.raises(AppError) as e:
        await call
    return e.value


async def test_stream_maps_parts_and_final_values_is_authoritative():
    parts = [StreamPart("metadata", {"run_id": "r"}),
             StreamPart("custom", {"type": "queued", "position": 2}),             # ADR-087: kapı dolu, sırada
             StreamPart("custom", {"type": "step_started", "kind": "documents", "status": "Belgelerde arıyor",
                                   "say": "Bakıyorum."}),
             StreamPart("custom", {"type": "step_started", "kind": "waiting", "status": None, "say": "x"}),
             StreamPart("custom", {"type": "step", "tool": "search_documents", "ok": True, "arguments": {"query": "x"}}),
             StreamPart("messages", [{"type": "AIMessageChunk", "content": "On dört "}, {}]),
             StreamPart("messages", [{"type": "AIMessageChunk", "content": "gün [Madde 2]"}, {}]),
             StreamPart("values", VALUES), StreamPart("end", None)]
    events = await _drain(AgentServiceClient(StubRuns(parts=parts)).stream("sk", "assistant:ik", MSGS, {}))
    assert events[0] == ChatQueued(2)
    assert events[1] == ChatStatus("Belgelerde arıyor")                         # durum satırı yoksa olay yok
    assert isinstance(events[2], ChatProgress) and events[2].step.tool == "search_documents"
    assert [e.text for e in events if isinstance(e, ChatDelta)] == ["On dört ", "gün [Madde 2]"]
    final = events[-1]
    assert isinstance(final, ChatAnswer) and final.answer == "On dört gün [1]"    # yetkili cevap (atıf onarımı)
    assert final.sources[0].document_id == D and final.usage.completion_tokens == 3


@pytest.mark.parametrize("payload,expected", [
    ({"position": 0, "reason": "code"}, ChatQueued(0, "code")), ({"position": 2, "reason": "code"}, ChatQueued(2, "code")),
    ({"position": 0}, ChatQueued(0)), ({}, ChatQueued(1)), ({"position": None, "reason": None}, ChatQueued(1))])
async def test_queue_event_keeps_zero_and_reason(payload, expected):
    """CAK: 0 = sıra geldi (1'e dönmez); alanın yokluğu 1 sayılır."""
    parts = [StreamPart("custom", {"type": "queued", **payload}), StreamPart("values", VALUES)]
    assert (await _drain(AgentServiceClient(StubRuns(parts=parts)).stream("sk", "a", MSGS, {})))[0] == expected


@pytest.mark.parametrize("parts,code", [
    ([StreamPart("messages", [{"content": "a"}, {}]), StreamPart("error", {"error": "content_blocked",
                                                                          "message": "koruma"})], "content_blocked"),
    ([StreamPart("error", {"error": "gateway_unavailable", "message": "x"})], "assistant_unavailable"),
    ([StreamPart("messages", [{"content": "a"}, {}]), StreamPart("end", None)], "assistant_unavailable")])
async def test_stream_error_parts(parts, code):
    with pytest.raises(AppError) as e:
        await _drain(AgentServiceClient(StubRuns(parts=parts)).stream("sk", "assistant:x", MSGS, {}))
    assert e.value.code == code


async def _drain(stream):
    return [e async for e in stream]


def _model(handler):
    return AgentModelChatClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "http://agent:8300", 30)


async def test_model_connection_error():
    def handler(request):
        raise httpx.ReadTimeout("yavaş")

    with pytest.raises(AppError) as e:
        await _model(handler).ask("sk", "strong", MSGS)
    assert e.value.code == "assistant_unavailable"


async def test_plain_model_sends_system_and_temperature_and_reads_usage():
    seen = {}

    def handler(request):
        seen.update(body=json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "selam"}}],
                                         "usage": {"prompt_tokens": 11, "completion_tokens": 2, "total_tokens": 13}})

    out = await _model(handler).ask("sk", "strong", MSGS, system="Kısa yaz.", temperature=0.7)
    assert seen["body"]["messages"] == [{"role": "system", "content": "Kısa yaz."}, {"role": "user", "content": "izin?"}]
    assert seen["body"]["temperature"] == 0.7 and seen["body"]["model"] == "strong"
    assert out.answer == "selam" and out.sources == () and (out.usage.prompt_tokens, out.usage.completion_tokens) == (11, 2)


async def test_missing_or_bad_usage_is_none():
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": "x"}}], "usage": "?"})
    assert (await _model(handler).ask("sk", "strong", MSGS)).usage is None


def _sse(*payloads):
    return "".join(f"data: {json.dumps(p, ensure_ascii=False)}\n\n" for p in payloads) + "data: [DONE]\n\n"


async def test_stream_plain_model_without_metadata_uses_collected_text():
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=_sse(
            {"choices": [{"index": 0, "delta": {"content": "Mer"}}]},
            {"choices": [{"index": 0, "delta": {"content": "haba"}}]},
            {"choices": [], "usage": {"prompt_tokens": 2, "completion_tokens": 2}}))
    events = [e async for e in _model(handler).stream("sk", "strong", MSGS, system="Kısa", temperature=0.5)]
    assert events[-1].answer == "Merhaba" and events[-1].usage.prompt_tokens == 2


def test_pending_action_carries_delegate_chain():
    """ADR-054: alt asistanın önerisi zinciriyle gelir (en çok 3 ad, kısa)."""
    from modules.conversations.adapters.agent_client import _pending
    p = _pending({"pending_action": {"id": "7f0c8a8e-8d0f-4a52-9c39-0b6f5c4b7a10", "connection": "Jira",
                                     "tool": "createJiraIssue", "arguments": {}, "expires_at": "2026-10-12T12:00:00+00:00",
                                     "via": ["a", "b", 3, "c", "d"]}})
    assert p is not None and p.via == ("a", "b", "c")
    assert _pending({"pending_action": {"id": "7f0c8a8e-8d0f-4a52-9c39-0b6f5c4b7a10", "connection": "Jira",
                                        "tool": "t", "arguments": {}, "expires_at": "2026-10-12T12:00:00+00:00"}}).via == ()


@pytest.mark.parametrize(("sent", "shown"), [({"outcome_unknown_before": True}, True), ({}, False),
                                             ({"outcome_unknown_before": "true"}, False)])
def test_pending_action_carries_the_unknown_outcome_warning(sent, shown):
    """CY2 Y3: önceki denemeye cevap gelmediyse kart uyarır; yalnızca tam `true` sayılır."""
    from modules.conversations.adapters.agent_client import _pending
    p = _pending({"pending_action": {"id": "7f0c8a8e-8d0f-4a52-9c39-0b6f5c4b7a10", "connection": "Jira", "tool": "t",
                                     "arguments": {}, "expires_at": "2026-10-12T12:00:00+00:00", **sent}})
    assert p is not None and p.outcome_unknown_before is shown


async def test_step_duration_is_kept_only_when_a_valid_count_of_ms():
    steps = [{"tool": "calculate", "arguments": {}, "ok": True, "duration_ms": 1250, "output": "2",
              "catalog": "atlassian-cloud", "title": "  Create   issue "},
             {"tool": "calculate", "arguments": {}, "ok": True, "duration_ms": -1},
             {"tool": "calculate", "arguments": {}, "ok": True, "duration_ms": True}]
    values = {**VALUES, "hisar": {**VALUES["hisar"], "steps": steps}}
    out = await AgentServiceClient(StubRuns(values)).ask("sk-chat", "assistant:dokuman", MSGS, {})
    assert [s.duration_ms for s in out.steps] == [1250, None, None] and out.steps[0].output == "2"
    assert (out.steps[0].catalog, out.steps[0].title, out.steps[1].catalog) == ("atlassian-cloud", "Create issue", None)


def test_portal_stream_encodes_status_line():
    """Portal SSE (göç 0096): araç başlayınca durum satırı."""
    import json

    from apps.portal_api.api.conversations.chat_io import _encode
    raw = _encode(ChatStatus("Belgelerde arıyor")).decode()
    assert json.loads(raw.removeprefix("data: ").strip()) == {"type": "status", "text": "Belgelerde arıyor"}
