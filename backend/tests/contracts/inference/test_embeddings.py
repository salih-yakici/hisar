"""inference `EmbeddingGateway` (ANAYASA §9 sözleşme testi; H18). Aynı testler sahteye ve LiteLLM uygulamasına
(sahte LiteLLM, httpx MockTransport).

Kullanıcı tarafı — ingest-worker ve rag-service şuna dayanır: vektörler girdi sırasıyla döner (LiteLLM `index`'e
göre); geçici hata `EmbeddingUnavailableError` (yeniden denenir); metadata (kiracı, amaç) isteğe aynen gider.
"""
import json

import httpx
import pytest

from modules.inference.adapters.litellm_embeddings import LiteLLMEmbeddings
from modules.inference.contract import EmbeddingGateway, EmbeddingUnavailableError
from tests.contracts.inference.fakes import FakeEmbeddings

DIMS = 4


def _litellm(state: dict) -> LiteLLMEmbeddings:
    def handler(request: httpx.Request) -> httpx.Response:
        if state.get("down"):
            return httpx.Response(503)
        body = json.loads(request.content)
        state["seen"] = (request.headers["authorization"], body["model"], body["metadata"])
        data = [{"index": i, "embedding": [float(len(t))] + [0.0] * (DIMS - 1)} for i, t in enumerate(body["input"])]
        return httpx.Response(200, json={"data": list(reversed(data))})          # sırasız gelse de sıralanır
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://litellm")
    return LiteLLMEmbeddings(http, "sk-sistem", "hisar-bge-m3", DIMS)


@pytest.fixture(params=["sahte", "litellm"])
def gateway(request):
    state: dict = {}
    if request.param == "sahte":
        fake = FakeEmbeddings(DIMS)
        return fake, lambda: setattr(fake, "down", True)
    return _litellm(state), lambda: state.update(down=True)


async def test_vectors_in_input_order(gateway):
    g, _ = gateway
    e: EmbeddingGateway = g
    out = await e.embed(["a", "bbb", "cc"], {"tenant_id": "t", "purpose": "ingest"})
    assert [v[0] for v in out] == [1.0, 3.0, 2.0] and all(len(v) == DIMS for v in out)


async def test_unavailable_is_retryable_error(gateway):
    g, take_down = gateway
    take_down()
    with pytest.raises(EmbeddingUnavailableError):
        await g.embed(["a"], {"purpose": "search"})


async def test_litellm_sends_key_model_and_metadata_and_checks_dimensions():
    state: dict = {}
    await _litellm(state).embed(["x"], {"tenant_id": "t1", "purpose": "search"})
    assert state["seen"] == ("Bearer sk-sistem", "hisar-bge-m3", {"tenant_id": "t1", "purpose": "search"})
    wrong = LiteLLMEmbeddings(httpx.AsyncClient(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0]}]})), base_url="http://l"),
        "k", "m", DIMS)
    with pytest.raises(RuntimeError, match="boyutu"):
        await wrong.embed(["x"], {})
