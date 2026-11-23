"""RRF ve arama akışı (sahte portlarla)."""
import uuid
from contextlib import asynccontextmanager

import pytest

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.inference.contract import EmbeddingUnavailableError
from modules.knowledge.adapters.no_reranker import NoReranker
from modules.knowledge.domain.fusion import rrf
from modules.knowledge.domain.search import Hit, RankList, SearchQuery, clean_query
from modules.knowledge.services.search_service import SearchService


def test_rrf_rewards_agreement_between_lists():
    fused = rrf([["a", "b", "c"], ["b", "c", "a"], ["b"]])
    assert [item for item, _ in fused] == ["b", "a", "c"]
    assert fused[0][1] == pytest.approx(1 / 62 + 1 / 61 + 1 / 61)


def test_weighted_rrf_lets_primary_list_lead():
    # İkincil listeler ("b"yi önde görüyor) yarım ağırlıkla vektörün birincisini geçemez
    fused = rrf([["a", "b"], ["b", "a"]], [1.0, 0.5])
    assert [i for i, _ in fused] == ["a", "b"]


def test_rrf_single_list_keeps_order_and_empty_is_empty():
    assert [i for i, _ in rrf([["x", "y", "z"]])] == ["x", "y", "z"]
    assert rrf([[], []]) == []


@pytest.mark.parametrize("raw", ["", "   ", "x" * 501])
def test_clean_query_rejects_empty_and_long(raw):
    with pytest.raises(AppError):
        clean_query(raw)


def test_clean_query_normalizes_whitespace_and_nfc():
    assert clean_query("  yıllık \n izin  ") == "yıllık izin"
    assert clean_query("İzin") == "İzin"


IDS = [uuid.uuid4() for _ in range(5)]


def _hit(cid):
    return Hit(cid, f"içerik {cid}", uuid.uuid4(), "a.txt", ("Madde 1",), 1, 1)


class FakeIndex:
    def __init__(self, ranked):
        self._ranked, self.vector_seen = ranked, "unset"

    async def ranked(self, query, vector, per_list):
        self.vector_seen = vector
        return {k: v for k, v in self._ranked.items() if k in query.lists}

    async def load(self, query, chunk_ids):
        return {cid: _hit(cid) for cid in chunk_ids if cid != IDS[4]}   # IDS[4]: ACL'den düştü



def _scope(index):
    @asynccontextmanager
    async def scope(tenant_id):
        yield index
    return scope


class FakeEmbedder:
    def __init__(self, down=False):
        self.down = down

    async def embed_query(self, text, tenant_id):
        if self.down:
            raise EmbeddingUnavailableError("x")
        return [0.1] * 4


class FakeLimits:
    def __init__(self, value=8):
        self.value = value

    async def get(self, tenant_id, limit):
        assert limit is Limit.CONTEXT_CHUNKS
        return self.value


def _query(**kw):
    base = dict(tenant_id=uuid.uuid4(), collection_ids=(uuid.uuid4(),), text="izin", user_groups=(), top_k=8)
    return SearchQuery(**(base | kw))


RANKED = {RankList.VECTOR: [IDS[0], IDS[1]], RankList.TURKISH: [IDS[1], IDS[2]], RankList.SIMPLE: [IDS[1], IDS[4]]}


async def test_search_fuses_and_drops_unloadable():
    svc = SearchService(_scope(FakeIndex(RANKED)), FakeEmbedder(), NoReranker(), FakeLimits(), 50, 0.5)
    hits = await svc.search(_query())
    assert [h.chunk_id for h in hits][:1] == [IDS[1]]
    assert IDS[4] not in [h.chunk_id for h in hits]
    assert hits[0].score > hits[1].score


async def test_top_k_capped_by_context_chunks_limit():
    svc = SearchService(_scope(FakeIndex(RANKED)), FakeEmbedder(), NoReranker(), FakeLimits(2), 50, 0.5)
    assert len(await svc.search(_query(top_k=8))) == 2


async def test_fts_only_lists_skip_embedding():
    index = FakeIndex(RANKED)
    svc = SearchService(_scope(index), FakeEmbedder(down=True), NoReranker(), FakeLimits(), 50, 0.5)
    hits = await svc.search(_query(lists=(RankList.SIMPLE,)))
    assert index.vector_seen is None and [h.chunk_id for h in hits] == [IDS[1]]


async def test_embedding_down_is_502():
    svc = SearchService(_scope(FakeIndex(RANKED)), FakeEmbedder(down=True), NoReranker(), FakeLimits(), 50, 0.5)
    with pytest.raises(AppError) as e:
        await svc.search(_query())
    assert e.value.code == "embedding_unavailable" and e.value.status == 502


async def test_no_collections_returns_nothing():
    svc = SearchService(_scope(FakeIndex(RANKED)), FakeEmbedder(), NoReranker(), FakeLimits(), 50, 0.5)
    assert await svc.search(_query(collection_ids=())) == []
