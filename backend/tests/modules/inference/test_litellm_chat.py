"""Yapılandırılmış model çağrısı (SES S5): LiteLLM'e kurum anahtarıyla, JSON şeması katı, sıcaklık 0; yanıt JSON'u
sözlüğe çevrilir, şemaya uymayan yanıt invalid_model_output; geçit hataları docs/03 kodlarına."""
import json

import httpx
import pytest

from hisar_core.errors import AppError
from modules.inference.adapters.litellm_chat import LiteLLMChat

SCHEMA = {"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"]}


def _reply(content: str) -> dict:
    return {"choices": [{"message": {"role": "assistant", "content": content}}]}


async def test_sends_schema_with_tenant_key_and_parses_json():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(path=request.url.path, auth=request.headers["authorization"], body=json.loads(request.content))
        return httpx.Response(200, json=_reply('{"summary": "Fatura itirazı"}'))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        out = await LiteLLMChat(http, 30, "http://litellm:4000").complete_json(
            "sk-kurum", "strong", "Sistem", "Transkript", SCHEMA, "analiz", {"batch": "b1"})
    assert out == {"summary": "Fatura itirazı"}
    body = seen["body"]
    assert (seen["path"], seen["auth"]) == ("/v1/chat/completions", "Bearer sk-kurum")
    assert body["model"] == "strong" and body["temperature"] == 0 and body["metadata"] == {"batch": "b1"}
    assert body["response_format"]["json_schema"] == {"name": "analiz", "schema": SCHEMA, "strict": True}
    assert [m["role"] for m in body["messages"]] == ["system", "user"]


@pytest.mark.parametrize(("response", "code"), [
    (httpx.Response(200, json=_reply("düz metin")), "invalid_model_output"),
    (httpx.Response(200, json=_reply("[1, 2]")), "invalid_model_output"),
    (httpx.Response(200, json={"choices": []}), "invalid_model_output"),
    (httpx.Response(403, json={}), "chat_model_not_allowed"),
    (httpx.Response(429, json={"error": {"type": "budget_exceeded"}}), "budget_exceeded"),
    (httpx.Response(429, json={}), "quota_exceeded"),
    (httpx.Response(504), "model_timeout"),
    (httpx.Response(500), "gateway_unavailable"),
    (httpx.Response(400, json={}), "gateway_rejected"),
])
async def test_errors_map_to_contract_codes(response, code):
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: response)) as http:
        with pytest.raises(AppError) as err:
            await LiteLLMChat(http, 30, "http://litellm:4000").complete_json("k", "strong", "s", "u", SCHEMA, "analiz")
    assert err.value.code == code


async def test_network_failure_and_timeout():
    def down(request):
        raise httpx.ConnectError("yok")

    def slow(request):
        raise httpx.ReadTimeout("yavaş")
    for handler, code in ((down, "gateway_unavailable"), (slow, "model_timeout")):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            with pytest.raises(AppError) as err:
                await LiteLLMChat(http, 30, "http://litellm:4000").complete_json("k", "strong", "s", "u", SCHEMA, "analiz")
        assert err.value.code == code
