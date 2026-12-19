"""RE security koşul 8 (K3): düşünme metni yanıtta, akışta, sonraki model isteğinin geçmişinde, checkpoint'te ve logda
yok. Model geçidi HTTP sınırında sahte (gerçek `LiteLLMGateway` ayrıştırması): her yanıt düşünmeyi iki adla da taşır
— vLLM doğrudan `reasoning`, LiteLLM `reasoning_content` (kayıt §7) — akışlı ve akışsız. `conversation_messages`'a giden
kayıt conversations sözleşme testinde (`tests/contracts/conversations/test_conversations.py`)."""
import json
import logging
import uuid
from dataclasses import replace

import httpx
import pytest
from langgraph.checkpoint.memory import InMemorySaver

from modules.harness.adapters.litellm import LiteLLMGateway
from modules.harness.domain import assistant as assistants
from modules.harness.domain.chat import Completion, Stream
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.inference.contract import ReasoningEffort, ReasoningSpec
from modules.studio.contract import RetrievalMode
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import CALLER, COL, Library, Limits, Search, Store, body

SECRET = "GİZLİ-DÜŞÜNCE-7f3a"            # düşünme metninin işareti; hiçbir çıktıda görünmemeli
THOUGHT = {"reasoning": f"{SECRET} vllm", "reasoning_content": f"{SECRET} litellm"}
SPEC = ReasoningSpec((ReasoningEffort.NONE, ReasoningEffort.HIGH), ReasoningEffort.NONE, ReasoningEffort.HIGH)
CALL = {"id": "c1", "type": "function", "function": {"name": "search_documents", "arguments": '{"query": "izin"}'}}
ANSWER = "Yıllık izin on dört gündür [1]."
USAGE = {"prompt_tokens": 10, "completion_tokens": 40, "total_tokens": 50,
         "completion_tokens_details": {"reasoning_tokens": 30}}


def _replies():
    """İlk tur: düşünme + araç çağrısı; ikinci tur: düşünme + cevap."""
    return [{"role": "assistant", "content": None, "tool_calls": [CALL], **THOUGHT},
            {"role": "assistant", "content": ANSWER, **THOUGHT}]


def _sse(message: dict) -> bytes:
    """Aynı ileti akış olarak: önce düşünme parçaları (iki adla), sonra metin ya da araç çağrısı, kullanım, [DONE]."""
    events: list[dict] = [{"choices": [{"index": 0, "delta": {"role": "assistant", **THOUGHT}}]},
                          {"choices": [{"index": 0, "delta": {"reasoning_content": f" {SECRET} 2"}}]}]
    for word in (message.get("content") or "").split(" "):
        if word:
            events.append({"choices": [{"index": 0, "delta": {"content": word + " "}}]})
    for i, call in enumerate(message.get("tool_calls") or []):
        events.append({"choices": [{"index": 0, "delta": {"tool_calls": [{"index": i, **call}]}}]})
    events.append({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
    events.append({"choices": [], "usage": USAGE})
    return b"".join(b"data: " + json.dumps(e, ensure_ascii=False).encode() + b"\n\n" for e in events) + \
        b"data: [DONE]\n\n"


class _Bytes(httpx.AsyncByteStream):
    def __init__(self, data: bytes) -> None:
        self._data = data

    async def __aiter__(self):
        yield self._data


class Gateway:
    """Sahte LiteLLM: gelen gövdeleri kaydeder, yanıtı akışlı ya da akışsız verir."""

    def __init__(self) -> None:
        self.replies, self.sent = _replies(), []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        sent = json.loads(request.content)
        self.sent.append(sent)
        message = self.replies.pop(0)
        if sent.get("stream"):
            return httpx.Response(200, stream=_Bytes(_sse(message)), headers={"content-type": "text/event-stream"})
        return httpx.Response(200, json={"choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
                                         "usage": USAGE})


@pytest.fixture(autouse=True)
def thinking_assistant(monkeypatch):
    monkeypatch.setitem(assistants.BUILTIN_ASSISTANTS, "document-assistant", replace(
        assistants.DOCUMENT_ASSISTANT, model="strong", retrieval=RetrievalMode.AUTO, require_sources=False,
        reasoning_effort=ReasoningEffort.HIGH))


def _logged(caplog) -> str:
    return "\n".join(f"{r.getMessage()} {r.__dict__!r}" for r in caplog.records)


async def _saved(saver: InMemorySaver) -> str:
    """Checkpoint'lerin çözülmüş hâli (durum ve bekleyen yazmalar); thread koşusu bitince de saklanır."""
    tuples = [t async for t in saver.alist(None)]
    return repr([(t.checkpoint, t.metadata, t.pending_writes) for t in tuples])


@pytest.mark.parametrize("stream", [False, True])
async def test_thinking_text_reaches_no_output_history_checkpoint_or_log(caplog, stream):
    gateway, saver = Gateway(), InMemorySaver()
    with caplog.at_level(logging.DEBUG):
        async with httpx.AsyncClient(base_url="http://litellm", transport=httpx.MockTransport(gateway)) as client:
            runner = AgentRunner(LiteLLMGateway(client), Limits(), Search(), Library(), ConcurrencyGate(), Store(),
                                 model_context=lambda role: 16384, model_reasoning=lambda role: SPEC,
                                 checkpoints=checkpoints_of(saver))
            out = await runner.handle(CALLER, body(stream=stream, metadata={"collection_ids": [str(COL)]}),
                                      run_id=uuid.uuid4(), thread=str(uuid.uuid4()))
            if stream:
                assert isinstance(out, Stream)
                raw = b"".join([c async for c in out.chunks]).decode()
            else:
                assert isinstance(out, Completion)
                raw = json.dumps(out.body, ensure_ascii=False)
    assert [s.get("reasoning_effort") for s in gateway.sent] == ["high", "high"]   # seviye gitti, düşünme geldi
    assert [bool(s.get("stream")) for s in gateway.sent] == [stream, stream]
    assert ANSWER.split(" [")[0] in raw                                           # cevap kullanıcıya ulaştı
    assert SECRET not in raw and "reasoning" not in raw                           # yanıt, metadata ve akış parçaları
    assert SECRET not in json.dumps(gateway.sent[1]["messages"], ensure_ascii=False)   # geçmişe yazılmadı
    saved = await _saved(saver)
    assert "on dört gündür" in saved and SECRET not in saved                       # checkpoint (thread iletileri)
    assert SECRET not in _logged(caplog)
