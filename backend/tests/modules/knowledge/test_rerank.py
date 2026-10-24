"""Yeniden sıralama (RR): LiteLLM adaptörü, GatewayReranker, aramanın düşüş yolu, rag-service bağlaması."""
import json
import uuid

import httpx
import pytest

from apps.rag_service.dependencies import build_reranker
from hisar_core import metrics
from modules.inference.adapters.litellm_rerank import LiteLLMRerank
from modules.inference.contract import RerankUnavailable
from modules.knowledge.adapters.rerankers import GatewayReranker, NoReranker
from modules.knowledge.domain.search import Hit
from modules.knowledge.services.search_service import SearchService
from tests.modules.knowledge.test_fusion_and_service import RANKED, FakeEmbedder, FakeIndex, FakeLimits, _query, _scope


def _client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://litellm")


async def test_adapter_sends_role_model_with_caller_key_and_maps_scores_by_index():
    seen = {}

    def handler(request):
        seen["auth"], seen["path"], seen["body"] = request.headers["authorization"], request.url.path, \
            json.loads(request.content)
        return httpx.Response(200, json={"results": [{"index": 1, "relevance_score": 0.9},
                                                     {"index": 0, "relevance_score": 0.2}]})
    async with _client(handler) as http:
        scores = await LiteLLMRerank(http, "sk-kurum", "hisar-qwen3-reranker-0.6b", 5).rerank("izin", ["a", "b"])
    assert scores == [0.2, 0.9]
    assert seen["auth"] == "Bearer sk-kurum" and seen["path"] == "/v1/rerank"
    assert seen["body"] == {"model": "hisar-qwen3-reranker-0.6b", "query": "izin", "documents": ["a", "b"],
                            "top_n": 2, "return_documents": False}


async def test_adapter_applies_model_instruction_format():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"results": [{"index": 0, "relevance_score": 0.7}]})
    async with _client(handler) as http:
        await LiteLLMRerank(http, "k", "m", 5, "<Q>{query}</Q>", "<D>{document}</D>").rerank("izin {x}", ["a"])
    assert seen["body"]["query"] == "<Q>izin {x}</Q>" and seen["body"]["documents"] == ["<D>a</D>"]


async def test_adapter_skips_call_without_documents():
    def handler(request):
        raise AssertionError("çağrılmamalı")
    async with _client(handler) as http:
        assert await LiteLLMRerank(http, "k", "m", 5).rerank("izin", []) == []


@pytest.mark.parametrize("respond", [
    lambda r: httpx.Response(500, text="x"),
    lambda r: httpx.Response(401, json={"error": "team not allowed"}),
    lambda r: httpx.Response(200, json={"results": [{"index": 0, "relevance_score": 0.5}]}),      # eksik puan
    lambda r: httpx.Response(200, json={"results": [{"index": 7, "relevance_score": 0.5}]}),      # yanlış sıra no
    lambda r: httpx.Response(200, json={"oops": True}),
    lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("yavaş")),
])
async def test_adapter_failures_are_rerank_unavailable(respond):
    async with _client(respond) as http:
        with pytest.raises(RerankUnavailable):
            await LiteLLMRerank(http, "k", "m", 5).rerank("izin", ["a", "b"])


class FakeGateway:
    def __init__(self, scores=None, down=False):
        self.scores, self.down, self.documents = scores, down, None

    async def rerank(self, query, documents):
        self.documents = documents
        if self.down:
            raise RerankUnavailable("HTTP 503")
        return self.scores or [float(i) for i in range(len(documents))]   # varsayılan: sıra tersine döner


async def test_search_reorders_by_model_score_and_cuts_top_k():
    gateway = FakeGateway()
    svc = SearchService(_scope(FakeIndex(RANKED)), FakeEmbedder(), GatewayReranker(gateway), FakeLimits(2), 50, 0.5)
    rrf_order = await SearchService(_scope(FakeIndex(RANKED)), FakeEmbedder(), NoReranker(), FakeLimits(), 50,
                                    0.5).search(_query())
    hits = await svc.search(_query())
    assert gateway.documents == [h.content for h in rrf_order]                # adaylar RRF sırasıyla, içerikleri
    assert [h.chunk_id for h in hits] == [h.chunk_id for h in reversed(rrf_order)][:2]
    assert [h.score for h in hits] == [2.0, 1.0]                              # puan modelin puanı


async def test_equal_scores_keep_rrf_order():
    hits = await GatewayReranker(FakeGateway([0.5, 0.5, 0.5])).rerank("q", [_h("a"), _h("b"), _h("c")], 3)
    assert [h.content for h in hits] == ["a", "b", "c"]


def _h(content):
    return Hit(uuid.uuid4(), content, uuid.uuid4(), "x.md", (), None, None, 0.01)


async def test_rerank_failure_falls_back_to_rrf_order(caplog):
    before = metrics.SEARCH_RERANK_FAILURES._value.get()
    plain = await SearchService(_scope(FakeIndex(RANKED)), FakeEmbedder(), NoReranker(), FakeLimits(), 50,
                                0.5).search(_query())
    svc = SearchService(_scope(FakeIndex(RANKED)), FakeEmbedder(), GatewayReranker(FakeGateway(down=True)),
                        FakeLimits(), 50, 0.5)
    hits = await svc.search(_query())
    assert [h.chunk_id for h in hits] == [h.chunk_id for h in plain]          # arama durmadı, RRF sırası
    assert metrics.SEARCH_RERANK_FAILURES._value.get() == before + 1
    record = next(r for r in caplog.records if r.getMessage() == "search.rerank_failed")
    assert record.reason == "HTTP 503" and "izin" not in str(record.__dict__)  # içerik loglanmaz


def _settings(reranker, backend="vllm"):
    from apps.rag_service.config import RagSettings
    return RagSettings(reranker=reranker, model_backend=backend)


def test_build_reranker_modes():
    assert isinstance(build_reranker(_settings("none", "ollama"), None)("k"), NoReranker)
    made = build_reranker(_settings("litellm"), "http")("sk-kurum")
    assert isinstance(made, GatewayReranker)
    assert made._gateway._key == "sk-kurum" and made._gateway._model == "hisar-qwen3-reranker-0.6b"
    with pytest.raises(RuntimeError, match="tanımsız"):
        build_reranker(_settings("cohere"), None)


def test_server_reranker_uses_catalog_instruction_format():
    """RR adım 4: Qwen3-Reranker talimat biçimi models.toml'dan (ham biçimde sıralama bozuluyordu)."""
    made = build_reranker(_settings("litellm"), "http")("k")._gateway
    assert "{query}" in made._query_format and "<Query>" in made._query_format
    assert made._document_format.startswith("<Document>: {document}")


def test_litellm_reranker_without_role_fails_at_startup():
    # Yerel katalogda yeniden sıralayıcı yok: yanlış ayar açılışta yakalanır
    with pytest.raises(Exception, match="reranker"):
        build_reranker(_settings("litellm", "ollama"), None)


