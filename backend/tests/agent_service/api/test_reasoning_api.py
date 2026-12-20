"""RE dış yüz (docs/03 › agent-service, asistan yolu): seviye asistanın tanımından gelir, istekteki
`reasoning_effort` yok sayılır; düşünme metni yanıtta ve akışta yok (security koşul 8). Gerçek uygulama (dış uç,
`ChatService`, geçit) ve yetenek bağlaması (`model_reasoning`, katalog `vllm` arka ucuyla: Qwen4 `reasoning` tablosu);
koşucunun veritabanı portları sahte. LiteLLM HTTP sınırında sahte, düşünmeyi iki adla da döner."""
import json
from http import HTTPStatus

import httpx
import pytest
from fastapi import Depends

from apps.agent_service.config import get_agent_settings
from apps.agent_service.dependencies import get_agent_runner, get_model_gateway, get_tenant_limits
from apps.agent_service.wiring.infra import model_reasoning
from modules.harness.ports import ModelGateway, StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.inference.adapters.toml_catalog import catalog
from modules.inference.contract import ReasoningEffort
from modules.studio.contract import Definition
from tests.modules.harness.test_agent_runner import Library, Limits, Search, Store

from .test_chat_api import FakeLiteLLM, _app

SECRET = "GİZLİ-DÜŞÜNCE-api"
THOUGHT = {"reasoning": SECRET, "reasoning_content": SECRET}
ANSWER = "On dört gün."


def _sse() -> bytes:
    events = [{"choices": [{"index": 0, "delta": {"role": "assistant", **THOUGHT}}]},
              {"choices": [{"index": 0, "delta": {"content": ANSWER}}]},
              {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
              {"choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 9, "total_tokens": 14}}]
    return b"".join(b"data: " + json.dumps(e, ensure_ascii=False).encode() + b"\n\n" for e in events) + \
        b"data: [DONE]\n\n"


class _Bytes(httpx.AsyncByteStream):
    def __init__(self, data: bytes) -> None:
        self._data = data

    async def __aiter__(self):
        yield self._data


class ThinkingLiteLLM(FakeLiteLLM):
    """Anahtar doğrulaması üst sınıftan; sohbet yanıtı düşünme alanlarıyla. Gelen gövdeler kaydedilir."""

    def __init__(self) -> None:
        super().__init__()
        self.bodies: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path != "/v1/chat/completions":
            return super().__call__(request)
        sent = json.loads(request.content)
        self.bodies.append(sent)
        if sent.get("stream"):
            return httpx.Response(200, stream=_Bytes(_sse()), headers={"content-type": "text/event-stream"})
        return httpx.Response(200, json={"choices": [{"index": 0, "finish_reason": "stop", "message": {
            "role": "assistant", "content": ANSWER, **THOUGHT}}], "usage": {"prompt_tokens": 5, "completion_tokens": 9,
                                                                         "total_tokens": 14}})


@pytest.fixture
async def api(monkeypatch):
    monkeypatch.setenv("MODEL_BACKEND", "vllm")         # Qwen4: düşünme tablosu olan katalog
    get_agent_settings.cache_clear()
    litellm = ThinkingLiteLLM()
    app = _app(litellm)
    definition = Definition("strong", "Sen İK asistanısın.", (), 0.1, reasoning_effort=ReasoningEffort.HIGH)
    s = get_agent_settings()

    def runner(models: ModelGateway = Depends(get_model_gateway)) -> AgentRunner:
        """Ürünün geçidi ve yetenek bağlaması; kiracı saati, koşu kaydı gibi veritabanı portları sahte (varsayılan)."""
        return AgentRunner(models, Limits(), Search(), Library(), ConcurrencyGate(),
                           Store(StoredAssistant("ik", "İK", definition, ())), model_name=catalog(
                               s.models_file, s.model_backend).name, model_context=lambda role: 16384,
                           model_reasoning=model_reasoning(s))
    app.dependency_overrides[get_agent_runner] = runner
    app.dependency_overrides[get_tenant_limits] = lambda: Limits()
    try:
        async with app.router.lifespan_context(app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://agent") as client:
            yield client, litellm
    finally:
        get_agent_settings.cache_clear()


@pytest.mark.parametrize("stream", [False, True])
async def test_assistant_path_ignores_request_level_and_returns_no_thinking_text(api, stream):
    client, litellm = api
    r = await client.post("/v1/chat/completions", headers={"Authorization": "Bearer sk-acme"}, json={
        "model": "assistant:ik", "stream": stream, "reasoning_effort": "xhigh",
        "messages": [{"role": "user", "content": "Yıllık izin kaç gün?"}]})
    assert r.status_code == HTTPStatus.OK
    assert [b["reasoning_effort"] for b in litellm.bodies] == ["high"]     # tanımın seviyesi; istekteki değil
    assert ANSWER in r.text
    assert SECRET not in r.text and "reasoning" not in r.text              # cevap, metadata, akış parçaları
