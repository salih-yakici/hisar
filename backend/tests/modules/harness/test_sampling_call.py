"""MAY adım 3: asistanın gelişmiş örnekleme değerleri ajan isteğinde — rolün bugünkü şemasıyla temizlenir, LiteLLM
gövdesine düz alan gider (`openai/` sağlayıcısı OpenAI dışı adı kendisi `extra_body`'ye taşır); şemasız rolde, aralık
dışında, boşken ve yedek modelde gönderilmez."""
import json
from dataclasses import replace

import httpx
import pytest

from modules.harness.adapters.litellm import LiteLLMGateway
from modules.harness.domain import assistant as assistants
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.inference.contract import SamplingName, SamplingParam
from modules.studio.contract import Definition, RetrievalMode
from tests.modules.harness.test_agent_runner import CALLER, Library, Limits, ScriptedModel, Search, Store, answer, body

SCHEMA = (SamplingParam(SamplingName.TOP_K, True, 1, 100, 20),
          SamplingParam(SamplingName.TOP_P, False, 0.05, 1.0, 0.8, 0.05))
NAMES = {n.value for n in SamplingName}
EMPTY = {"role": "assistant", "content": ""}


def schema_of(role: str) -> tuple[SamplingParam, ...]:
    return SCHEMA if role == "strong" else ()


def assistant(monkeypatch, sampling):
    monkeypatch.setitem(assistants.BUILTIN_ASSISTANTS, "document-assistant", replace(
        assistants.DOCUMENT_ASSISTANT, model="strong", retrieval=RetrievalMode.AUTO, require_sources=False,
        sampling=sampling))


def runner(model, limits=None, sampling=schema_of, **kw):
    return AgentRunner(model, limits or Limits(), Search(), Library(), ConcurrencyGate(), Store(),
                       model_context=lambda role: 16384, model_sampling=sampling, **kw)


def sent_sampling(call_body: dict) -> dict:
    return {k: v for k, v in call_body.items() if k in NAMES}


async def test_values_reach_litellm_body_as_flat_fields(monkeypatch):
    assistant(monkeypatch, {"top_k": 40.0, "top_p": 0.9})
    sent: list[dict] = []

    def litellm(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": "ok"}}],
                                         "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})

    async with httpx.AsyncClient(base_url="http://litellm", transport=httpx.MockTransport(litellm)) as client:
        await runner(LiteLLMGateway(client)).handle(CALLER, body())
    assert sent and sent_sampling(sent[0]) == {"top_k": 40, "top_p": 0.9}
    assert isinstance(sent[0]["top_k"], int) and "extra_body" not in sent[0]       # tamsayı adda int, düz alan
    assert sent[0]["temperature"] == assistants.DOCUMENT_ASSISTANT.temperature   # denetim alanı ezilmez


@pytest.mark.parametrize("sampling,schema,expected", [
    ({"top_k": 40}, lambda role: (), {}),                     # rolün modeli şemasız → hiçbiri
    ({"top_k": 500, "top_p": 0.9}, schema_of, {"top_p": 0.9}),  # aralık dışı düşer, geçerli olan gider
    ({"min_p": 0.1}, schema_of, {}),                          # şemada olmayan ad (model değişti)
    ({}, schema_of, {}),                                      # boş → anahtar yok (modelin önerisi)
])
async def test_values_are_cleaned_with_the_roles_current_schema(monkeypatch, sampling, schema, expected):
    assistant(monkeypatch, sampling)
    model = ScriptedModel(answer("ok"))
    await runner(model, sampling=schema).handle(CALLER, body())
    assert sent_sampling(model.calls[0][1]) == expected


async def test_runner_without_schema_sends_nothing(monkeypatch):
    assistant(monkeypatch, {"top_k": 40})
    model = ScriptedModel(answer("ok"))
    await AgentRunner(model, Limits(), Search(), Library(), ConcurrencyGate(), Store(),
                      model_context=lambda role: 16384).handle(CALLER, body())
    assert sent_sampling(model.calls[0][1]) == {}


async def test_fallback_copy_does_not_send_values(monkeypatch):
    assistant(monkeypatch, {"top_k": 40})
    model = ScriptedModel(EMPTY, EMPTY, answer("Yedekten."))
    await runner(model, Limits(agent_empty_retries=1, agent_fallback_enabled=1),
                 model_fallback=lambda role: "hisar-yedek").handle(CALLER, body())
    first, last = model.calls[0][1], model.calls[-1][1]
    assert first["model"] != "hisar-yedek" and sent_sampling(first) == {"top_k": 40}
    assert last["model"] == "hisar-yedek" and sent_sampling(last) == {}          # yedek kendi önerisiyle


async def test_draft_run_sends_its_sampling(monkeypatch):
    assistant(monkeypatch, {})
    spec = Definition("strong", "Taslak", ("search_documents",), 0.1).to_dict() | {"sampling": {"top_k": 30}}
    model = ScriptedModel(answer("ok"))
    portal = replace(CALLER, purpose="portal-chat")
    await runner(model).handle(portal, body(model="assistant:draft", metadata={"draft": {"definition": spec}}))
    assert sent_sampling(model.calls[0][1]) == {"top_k": 30}
