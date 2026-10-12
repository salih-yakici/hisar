"""AgentServiceClient: istek biçimi ve hata eşlemesi."""
import json
import uuid

import httpx
import pytest

from hisar_core.errors import AppError
from portal_api.adapters.agent_client import AgentServiceClient
from portal_api.domain.chat import ChatMessage

C, D = uuid.uuid4(), uuid.uuid4()
MSGS = [ChatMessage("user", "izin?")]


def _client(handler):
    return AgentServiceClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "http://agent:8300", 30)


async def test_sends_openai_request_with_key_and_collections():
    seen = {}

    def handler(request):
        seen.update(auth=request.headers["authorization"], url=str(request.url), body=json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "cevap"}}], "metadata": {
            "sources": [{"n": 1, "document_id": str(D), "filename": "a.pdf", "heading_path": ["B"], "page_from": 2}],
            "steps": [{"tool": "calculate", "arguments": {"expression": "1+1"}, "ok": True}]}})

    out = await _client(handler).ask("sk-chat", "assistant:dokuman-asistani", MSGS, {"collection_ids": [str(C)]})
    assert seen["auth"] == "Bearer sk-chat" and seen["url"] == "http://agent:8300/v1/chat/completions"
    assert seen["body"] == {"model": "assistant:dokuman-asistani", "messages": [{"role": "user", "content": "izin?"}],
                            "metadata": {"collection_ids": [str(C)]}}
    assert out.answer == "cevap" and out.sources[0].document_id == D and out.steps[0].tool == "calculate"


@pytest.mark.parametrize("status,code,expected", [
    (401, "invalid_api_key", "invalid_api_key"), (429, "agent_busy", "agent_busy"),
    (429, "quota_exceeded", "rate_limited"), (502, "gateway_unavailable", "assistant_unavailable"),
    (404, "assistant_not_found", "assistant_unavailable")])
async def test_error_mapping(status, code, expected):
    handler = lambda r: httpx.Response(status, json={"error": {"code": code}})  # noqa: E731
    with pytest.raises(AppError) as e:
        await _client(handler).ask("sk", "assistant:x", MSGS, {})
    assert e.value.code == expected


async def test_connection_error():
    def handler(request):
        raise httpx.ReadTimeout("yavaş")

    with pytest.raises(AppError) as e:
        await _client(handler).ask("sk", "assistant:x", MSGS, {})
    assert e.value.code == "assistant_unavailable"


async def test_plain_model_sends_system_and_temperature_and_reads_usage():
    seen = {}

    def handler(request):
        seen.update(body=json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "selam"}}],
                                         "usage": {"prompt_tokens": 11, "completion_tokens": 2, "total_tokens": 13}})

    out = await _client(handler).ask("sk", "strong", MSGS, {}, system="Kısa yaz.", temperature=0.7)
    assert seen["body"]["messages"] == [{"role": "system", "content": "Kısa yaz."}, {"role": "user", "content": "izin?"}]
    assert seen["body"]["temperature"] == 0.7 and seen["body"]["model"] == "strong"
    assert out.answer == "selam" and out.sources == () and (out.usage.prompt_tokens, out.usage.completion_tokens) == (11, 2)


async def test_missing_or_bad_usage_is_none():
    handler = lambda r: httpx.Response(200, json={"choices": [{"message": {"content": "x"}}], "usage": "?"})  # noqa: E731
    assert (await _client(handler).ask("sk", "strong", MSGS, {})).usage is None


def _sse(*payloads):
    return "".join(f"data: {json.dumps(p, ensure_ascii=False)}\n\n" for p in payloads) + "data: [DONE]\n\n"


async def test_stream_parses_steps_deltas_and_authoritative_answer():
    from portal_api.domain.chat import ChatAnswer, ChatDelta, ChatProgress
    seen = {}

    def handler(request):
        seen.update(body=json.loads(request.content))
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, text=_sse(
            {"choices": [{"index": 0, "delta": {"role": "assistant"}}]},
            {"choices": [{"index": 0, "delta": {}}], "hisar": {"type": "step", "tool": "search_documents", "ok": True,
                                                               "arguments": {"query": "izin"}}},
            {"choices": [{"index": 0, "delta": {"content": "On dört "}}]},
            {"choices": [{"index": 0, "delta": {"content": "gün [Madde 2]"}}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 5, "completion_tokens": 3},
             "metadata": {"answer": "On dört gün [1]", "steps": [], "sources": [
                 {"n": 1, "document_id": str(D), "filename": "a.pdf", "heading_path": [], "page_from": None}]}}))

    events = [e async for e in _client(handler).stream("sk", "assistant:ik", MSGS, {})]
    assert seen["body"]["stream"] is True and seen["body"]["stream_options"] == {"include_usage": True}
    assert isinstance(events[0], ChatProgress) and events[0].step.tool == "search_documents"
    assert [e.text for e in events if isinstance(e, ChatDelta)] == ["On dört ", "gün [Madde 2]"]
    final = events[-1]
    assert isinstance(final, ChatAnswer) and final.answer == "On dört gün [1]"    # yetkili cevap (atıf onarımı)
    assert final.sources[0].document_id == D and final.usage.completion_tokens == 3


async def test_stream_plain_model_without_metadata_uses_collected_text():
    handler = lambda r: httpx.Response(200, text=_sse(  # noqa: E731
        {"choices": [{"index": 0, "delta": {"content": "Mer"}}]}, {"choices": [{"index": 0, "delta": {"content": "haba"}}]},
        {"choices": [], "usage": {"prompt_tokens": 2, "completion_tokens": 2}}))
    events = [e async for e in _client(handler).stream("sk", "strong", MSGS, {}, system="Kısa", temperature=0.5)]
    assert events[-1].answer == "Merhaba" and events[-1].usage.prompt_tokens == 2


@pytest.mark.parametrize("status,payload,code", [
    (401, None, "invalid_api_key"), (429, None, "agent_busy"),
    (200, {"error": {"code": "content_blocked", "message": "koruma"}}, "content_blocked"),
    (200, {"error": {"code": "gateway_unavailable", "message": "x"}}, "assistant_unavailable")])
async def test_stream_errors(status, payload, code):
    def handler(request):
        if status != 200:
            return httpx.Response(status, json={"error": {"code": "agent_busy" if status == 429 else "x"}})
        return httpx.Response(200, text=_sse({"choices": [{"index": 0, "delta": {"content": "a"}}]}, payload))

    with pytest.raises(AppError) as e:
        [ev async for ev in _client(handler).stream("sk", "assistant:x", MSGS, {})]
    assert e.value.code == code


def test_pending_action_carries_delegate_chain():
    """ADR-054: alt asistanın önerisi zinciriyle gelir (en çok 3 ad, kısa)."""
    from portal_api.adapters.agent_client import _pending
    p = _pending({"pending_action": {"id": "7f0c8a8e-8d0f-4a52-9c39-0b6f5c4b7a10", "connection": "Jira",
                                     "tool": "createJiraIssue", "arguments": {}, "expires_at": "2026-10-12T12:00:00+00:00",
                                     "via": ["a", "b", 3, "c", "d"]}})
    assert p is not None and p.via == ("a", "b", "c")
    assert _pending({"pending_action": {"id": "7f0c8a8e-8d0f-4a52-9c39-0b6f5c4b7a10", "connection": "Jira",
                                        "tool": "t", "arguments": {}, "expires_at": "2026-10-12T12:00:00+00:00"}}).via == ()
