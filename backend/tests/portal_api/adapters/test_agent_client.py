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
