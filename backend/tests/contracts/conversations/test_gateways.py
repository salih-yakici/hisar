"""conversations `AssistantGateway` (asistan koşusu) ve `ModelGateway` (düz model) (ANAYASA §9 sözleşme testi;
DZ3 A1). Aynı testler sahteye ve gerçek istemciye; gerçek taraf agent-service'in kendi FastAPI uygulamasına süreç
içi `httpx.ASGITransport` ile bağlanır (CI'da koşar):
- `AgentServiceClient` → `HttpRuns` (`langgraph_sdk`) → agent-service'in Agent Protocol uçları (`/runs/wait`,
  `/runs/stream`); koşucunun (LangGraph ajanı) yerine harness `ChatService`'e kayıtlı senaryo, gerçek Agent Protocol
  kodlayıcısıyla (`AgentProtocolParts`; emsal tests/contracts/harness/test_runs.py);
- `AgentModelChatClient` → agent-service'in `/v1/chat/completions` ucu → harness `ChatService` → LiteLLM geçidi; yalnızca
  LiteLLM `httpx.MockTransport` (tests/agent_service/api/test_chat_api.py düzeni).
İki tarafta anahtar doğrulaması aynı kaynaktan: `FakeApiKeyGateway`'in bastığı portal sohbet anahtarı (agent-service'te
`get_caller` bu kaydı okur; LiteLLM anahtar kaydının kendisi platform testlerinde). Senaryonun cevabı portal
testlerinin sahte cevabıyla aynı.

Kullanıcı tarafı — portal sohbeti (`CallSender`), playground, değerlendirme yargıcı ve soru önerisi şuna dayanır:
- `ask` son cevabı verir: metin, kaynaklar, adımlar, kullanım; `stream` sırayla adımlar (`ChatProgress`), metin
  parçaları (`ChatDelta`; birleşimi cevap) ve sonda `ask` ile aynı `ChatAnswer`;
- bağlam (`metadata`: koleksiyonlar, onay kararı) koşucuya ulaşır; düz modelde sistem iletisi ve sıcaklık modele
  ulaşır;
- düşünme metni (RE, security koşul 8): koşucunun yanıtında `reasoning_content` / `reasoning` olsa da cevaba, akış
  parçalarına ve `ChatAnswer`'a girmez (konuşmaya yazılan bu; saklama tarafı test_conversations.py);
- geçersiz / silinmiş anahtar `invalid_api_key` 401 (`CallSender` bunu görünce anahtarı bir kez yeniler); servise
  ulaşılamazsa `assistant_unavailable` 502; akış ortasında kesilirse metin parçalarından sonra `AppError`
  (cevap yok; portal yarım cevabı kaydetmez).
"""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import Request

from apps.agent_service.api.auth import get_caller
from apps.agent_service.dependencies import get_chat_service
from apps.agent_service.main import create_app
from hisar_core.errors import AppError
from modules.conversations.adapters.agent_client import AgentModelChatClient, AgentServiceClient
from modules.conversations.contract import (
    AssistantGateway,
    ChatAnswer,
    ChatDelta,
    ChatMessage,
    ChatProgress,
    ChatUsage,
    ModelGateway,
)
from modules.harness.adapters.http_runs import HttpRuns
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.chat import Completion, Stream
from modules.harness.domain.run_stream import AgentProtocolParts
from modules.harness.services.chat_service import ChatService
from tests.agent_service.api.test_chat_api import _app, _Bytes
from tests.agent_service.fakes import FakeTenantLimits
from tests.contracts.conversations.fakes import FakeAssistantGateway, FakeModelGateway
from tests.contracts.platform.fakes import FakeApiKeyGateway

TENANT = uuid4()
ASK = [ChatMessage("user", "Yıllık izin kaç gün?")]
# portal testlerinin sahte cevabı (FakeAssistantGateway): senaryo agent-service'te aynısını üretir
ANSWER, USAGE = "On dört gün [1].", {"prompt_tokens": 900, "completion_tokens": 40}
SOURCE = {"n": 1, "filename": "izin.md", "heading_path": ["Madde 2"], "page_from": 3}
STEP = {"tool": "search_documents", "arguments": {"query": "yıllık izin"}, "ok": True}


def _down() -> httpx.AsyncClient:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("bağlantı reddedildi")
    return httpx.AsyncClient(transport=httpx.MockTransport(refuse), base_url="http://agent")


def _caller_from(gateway: FakeApiKeyGateway):
    """agent-service'in anahtar doğrulaması (LiteLLM anahtar kaydı yerine): sahte geçidin bastığı, silinmemiş portal
    sohbet anahtarı; yoksa agent-service'in 401'i."""
    async def caller(request: Request) -> CallerKey:
        key = request.headers.get("authorization", "").removeprefix("Bearer ")
        entry = gateway.chat_secrets.get(key)
        if entry is None or entry[0] not in gateway.keys:
            raise AppError("invalid_api_key", 401, "API anahtarı geçersiz")
        return CallerKey(key, TENANT, "portal", f"team-{TENANT}", entry[1], purpose="portal-chat", user="kc-acme",
                         background=True)
    return caller


async def _key(gateway: FakeApiKeyGateway) -> tuple[str, str]:
    return await gateway.create_chat_key(f"team-{TENANT}", TENANT, "acme", ("ik",), 3600)


# --- AssistantGateway ----------------------------------------------------------------------------------------
class Scenario:
    """agent-service'te koşucunun yerine: portal sahtesinin cevabı (adım, sonra kelime kelime metin, sonda son durum);
    `broken` iken bir parça metinden sonra akış hatası."""

    def __init__(self) -> None:
        self.broken = False
        self.contexts: list[dict] = []

    async def __call__(self, caller, body, *, protocol):
        self.contexts.append(dict(body["metadata"]))
        meta = {"sources": [SOURCE | {"document_id": str(uuid4())}], "steps": [STEP]}
        completion = {"choices": [{"message": {"content": ANSWER}}], "metadata": meta, "usage": USAGE}
        if not body["stream"]:
            return Completion(completion)
        parts = AgentProtocolParts()

        async def chunks():
            yield parts.start()
            if self.broken:
                yield parts.delta("Yarım ")
                yield parts.error({"code": "upstream_lost", "message": "kesildi"})
                yield parts.end()
                return
            yield parts.step({"type": "step", **STEP})
            for word in ANSWER.split(" "):
                yield parts.delta(word + " ")
            yield parts.done(completion, ANSWER)
            yield parts.end()
        return Stream(chunks())


# Düşünme metni (RE): modelin iki alan adı (adım 0: vLLM `reasoning`, LiteLLM `reasoning_content`); hiçbir çıktıda yok
THOUGHT = "GIZLI-DUSUNCE-7f3a"


class ThinkingScenario(Scenario):
    """Koşucunun yanıtı düşünme metni taşır: son iletide iki alan adında, akışta `additional_kwargs`'ta ayrı parça."""

    async def __call__(self, caller, body, *, protocol):
        meta = {"sources": [SOURCE | {"document_id": str(uuid4())}], "steps": [STEP]}
        message = {"content": ANSWER, "reasoning_content": THOUGHT, "reasoning": THOUGHT}
        completion = {"choices": [{"message": message}], "metadata": meta, "usage": USAGE}
        if not body["stream"]:
            return Completion(completion)
        parts = AgentProtocolParts()
        thinking = [{"type": "AIMessageChunk", "content": "", "id": "run-dusunce",
                     "additional_kwargs": {"reasoning_content": THOUGHT, "reasoning": THOUGHT}}, {}]

        async def chunks():
            yield parts.start()
            yield f"event: messages\ndata: {json.dumps(thinking)}\n\n".encode()
            for word in ANSWER.split(" "):
                yield parts.delta(word + " ")
            yield parts.done(completion, ANSWER)
            yield parts.end()
        return Stream(chunks())


@asynccontextmanager
async def agent_service(gateway: FakeApiKeyGateway, scenario: Scenario) -> AsyncIterator[AgentServiceClient]:
    """agent-service'in kendi uygulaması süreç içinde; koşucunun yerine `scenario` (`assistant:` öneki)."""
    app, chat = create_app(), ChatService(None, FakeTenantLimits())
    chat.register_prefix("assistant:", scenario)
    app.dependency_overrides[get_caller] = _caller_from(gateway)
    app.dependency_overrides[get_chat_service] = lambda: chat
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent") as http:
        yield AgentServiceClient(HttpRuns(http))


async def test_thinking_text_never_reaches_answer_or_stream():
    gateway = FakeApiKeyGateway()
    _, key = await _key(gateway)
    async with agent_service(gateway, ThinkingScenario()) as gw:
        answer = await gw.ask(key, "assistant:ik", ASK, {})
        events = [e async for e in gw.stream(key, "assistant:ik", ASK, {})]
    assert answer.answer == ANSWER and THOUGHT not in repr(answer)
    assert isinstance(events[-1], ChatAnswer) and events[-1].answer == ANSWER
    assert "".join(e.text for e in events if isinstance(e, ChatDelta)).strip() == ANSWER
    assert THOUGHT not in repr(events)


@pytest.fixture(params=["sahte", "agent"])
async def assistants(request):
    gateway = FakeApiKeyGateway()
    if request.param == "sahte":
        fake = FakeAssistantGateway(gateway)

        def broken(on):
            fake.fail_mid_stream = on

        def down():
            fake.down = True
            return fake
        yield SimpleNamespace(gw=fake, keys=gateway, seen=lambda: [c["metadata"] for c in fake.calls],
                              broken=broken, down=down)
        return
    scenario, app = Scenario(), create_app()
    chat = ChatService(None, FakeTenantLimits())
    chat.register_prefix("assistant:", scenario)
    app.dependency_overrides[get_caller] = _caller_from(gateway)
    app.dependency_overrides[get_chat_service] = lambda: chat
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent") as http, \
            _down() as dead:
        def broken(on):
            scenario.broken = on
        yield SimpleNamespace(gw=AgentServiceClient(HttpRuns(http)), keys=gateway, seen=lambda: scenario.contexts,
                              broken=broken, down=lambda: AgentServiceClient(HttpRuns(dead)))


def _same(a: ChatAnswer, b: ChatAnswer) -> None:
    assert (a.answer, a.steps, a.usage) == (b.answer, b.steps, b.usage)
    assert [(s.n, s.filename, s.heading_path, s.page_from) for s in a.sources] == [
        (s.n, s.filename, s.heading_path, s.page_from) for s in b.sources]


async def test_assistant_ask_and_stream(assistants):
    gw: AssistantGateway = assistants.gw
    _, key = await _key(assistants.keys)
    collection = str(uuid4())
    answer = await gw.ask(key, "assistant:ik", ASK, {"collection_ids": [collection]})
    assert answer.answer == ANSWER and answer.usage == ChatUsage(900, 40)
    (source,) = answer.sources
    assert (source.n, source.filename, source.heading_path, source.page_from) == (1, "izin.md", ("Madde 2",), 3)
    assert isinstance(source.document_id, UUID)
    assert [(s.tool, s.arguments, s.ok) for s in answer.steps] == [("search_documents", {"query": "yıllık izin"},
                                                                    True)]
    assert assistants.seen()[-1] == {"collection_ids": [collection]}          # bağlam koşucuya ulaştı

    events = [e async for e in gw.stream(key, "assistant:ik", ASK, {"collection_ids": [collection]})]
    assert isinstance(events[-1], ChatAnswer) and not any(isinstance(e, ChatAnswer) for e in events[:-1])
    assert [e.step for e in events if isinstance(e, ChatProgress)] == list(answer.steps)
    assert "".join(e.text for e in events if isinstance(e, ChatDelta)).strip() == ANSWER
    _same(events[-1], answer)

    action = {"id": str(uuid4()), "decision": "approve"}
    await gw.ask(key, "assistant:ik", ASK, {"hisar_action": action})
    seen = assistants.seen()[-1]["hisar_action"]                               # onay kararı devam komutuyla
    assert (seen["id"], seen["decision"]) == (action["id"], "approve")


async def test_assistant_errors(assistants):
    gw: AssistantGateway = assistants.gw
    key_id, key = await _key(assistants.keys)
    await assistants.keys.delete_key(key_id)                                   # silinmiş anahtar
    for call in (gw.ask(key, "assistant:ik", ASK, {}), _drain(gw.stream(key, "assistant:ik", ASK, {})),
                 gw.ask("sk-uydurma", "assistant:ik", ASK, {})):
        with pytest.raises(AppError) as e:
            await call
        assert (e.value.code, e.value.status) == ("invalid_api_key", 401)

    _, key = await _key(assistants.keys)
    assistants.broken(True)
    events = []
    with pytest.raises(AppError) as e:
        async for event in gw.stream(key, "assistant:ik", ASK, {}):
            events.append(event)
    assert (e.value.code, e.value.status) == ("assistant_unavailable", 502)
    assert events and all(isinstance(x, ChatDelta) for x in events)            # cevap yok
    assistants.broken(False)

    down = assistants.down()
    for call in (down.ask(key, "assistant:ik", ASK, {}), _drain(down.stream(key, "assistant:ik", ASK, {}))):
        with pytest.raises(AppError) as e:
            await call
        assert (e.value.code, e.value.status) == ("assistant_unavailable", 502)


async def _drain(stream):
    return [e async for e in stream]


# --- ModelGateway --------------------------------------------------------------------------------------------
class LiteLLM:
    """LiteLLM geçidi yerine (agent-service'in arkası): düz modelin cevabı portal sahtesininkiyle aynı; gelen gövdeler
    kaydedilir."""

    def __init__(self) -> None:
        self.bodies: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path != "/v1/chat/completions":
            return httpx.Response(404)
        body = json.loads(request.content)
        self.bodies.append(body)
        usage = {"prompt_tokens": 12, "completion_tokens": 3}
        if not body.get("stream"):
            return httpx.Response(200, json={"choices": [{"index": 0, "message": {"role": "assistant",
                                                                                     "content": "Merhaba!"}}],
                                             "usage": usage})
        events = [{"choices": [{"index": 0, "delta": {"content": "Mer"}}]},
                  {"choices": [{"index": 0, "delta": {"content": "haba!"}}]},
                  {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": usage}]
        data = b"".join(b"data: " + json.dumps(e).encode() + b"\n\n" for e in events) + b"data: [DONE]\n\n"
        return httpx.Response(200, stream=_Bytes(data), headers={"content-type": "text/event-stream"})


@pytest.fixture(params=["sahte", "agent"])
async def models(request):
    gateway = FakeApiKeyGateway()
    if request.param == "sahte":
        assistants = FakeAssistantGateway(gateway)

        def down():
            assistants.down = True
            return FakeModelGateway(assistants)
        yield SimpleNamespace(gw=FakeModelGateway(assistants), keys=gateway, down=down,
                              seen=lambda: [(c["system"], c["temperature"], c["messages"][-1].content)
                                            for c in assistants.calls])
        return
    litellm = LiteLLM()
    app = _app(litellm)
    app.dependency_overrides[get_caller] = _caller_from(gateway)

    def seen():
        out = []
        for b in litellm.bodies:
            system = b["messages"][0]["content"] if b["messages"][0]["role"] == "system" else None
            out.append((system, b.get("temperature"), b["messages"][-1]["content"]))
        return out
    async with app.router.lifespan_context(app), \
            httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent") as http, _down() as dead:
        yield SimpleNamespace(gw=AgentModelChatClient(http, "http://agent", 10), keys=gateway, seen=seen,
                              down=lambda: AgentModelChatClient(dead, "http://agent", 10))


async def test_model_ask_and_stream(models):
    gw: ModelGateway = models.gw
    _, key = await _key(models.keys)
    answer = await gw.ask(key, "strong", ASK, "Kısa cevap ver.", 0.2)
    assert (answer.answer, answer.sources, answer.steps, answer.usage) == ("Merhaba!", (), (), ChatUsage(12, 3))
    assert models.seen()[-1] == ("Kısa cevap ver.", 0.2, "Yıllık izin kaç gün?")
    await gw.ask(key, "strong", ASK)
    assert models.seen()[-1] == (None, None, "Yıllık izin kaç gün?")          # sistem / sıcaklık yoksa gönderilmez

    events = [e async for e in gw.stream(key, "strong", ASK, "Kısa cevap ver.", 0.0)]
    assert isinstance(events[-1], ChatAnswer) and all(isinstance(e, ChatDelta) for e in events[:-1])
    assert "".join(e.text for e in events[:-1]).strip() == "Merhaba!" == events[-1].answer
    assert events[-1].usage == ChatUsage(12, 3)
    assert models.seen()[-1] == ("Kısa cevap ver.", 0.0, "Yıllık izin kaç gün?")


async def test_model_errors(models):
    gw: ModelGateway = models.gw
    key_id, key = await _key(models.keys)
    await models.keys.delete_key(key_id)
    for call in (gw.ask(key, "strong", ASK), _drain(gw.stream(key, "strong", ASK))):
        with pytest.raises(AppError) as e:
            await call
        assert (e.value.code, e.value.status) == ("invalid_api_key", 401)
    _, key = await _key(models.keys)
    down = models.down()
    for call in (down.ask(key, "strong", ASK), _drain(down.stream(key, "strong", ASK))):
        with pytest.raises(AppError) as e:
            await call
        assert (e.value.code, e.value.status) == ("assistant_unavailable", 502)
