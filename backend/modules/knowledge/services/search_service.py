from __future__ import annotations

import logging
from dataclasses import replace

from hisar_core import metrics
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.inference.contract import EmbeddingUnavailableError, RerankUnavailableError
from modules.knowledge.domain.fusion import rrf
from modules.knowledge.domain.search import Hit, RankList, SearchQuery
from modules.knowledge.ports import IndexScope, QueryEmbedder, Reranker, TenantLimits

log = logging.getLogger("hisar.search")


class SearchService:
    """Hibrit arama (docs/06): vektör + iki FTS listesi → RRF → yeniden sıralama → top_k."""

    def __init__(self, index: IndexScope, embedder: QueryEmbedder, reranker: Reranker, limits: TenantLimits,
                 per_list: int, fts_weight: float) -> None:
        self._index, self._embedder, self._reranker, self._limits = index, embedder, reranker, limits
        self._per_list, self._fts_weight = per_list, fts_weight

    async def search(self, query: SearchQuery) -> list[Hit]:
        if not query.collection_ids:
            return []
        top_k = min(query.top_k, await self._limits.get(query.tenant_id, Limit.CONTEXT_CHUNKS))
        vector = None
        if RankList.VECTOR in query.lists:
            try:
                vector = await self._embedder.embed_query(query.text, query.tenant_id)
            except EmbeddingUnavailableError:
                raise AppError("embedding_unavailable", 502, "Gömme modeli yanıt vermedi") from None
        # Vektör listesi tam ağırlık; FTS listeleri yardımcı (docs/06 › Ölçüm sonuçları)
        weights = [1.0 if name is RankList.VECTOR else self._fts_weight for name in query.lists]
        async with self._index(query.tenant_id) as index:
            ranked = await index.ranked(query, vector, self._per_list)
            fused = rrf([ranked.get(name, []) for name in query.lists], weights)
            # Yeniden sıralayıcı adayları RRF'nin ilk diliminden alır; yoksa doğrudan top_k
            candidates = fused[: max(top_k * 3, top_k)]
            hits = await index.load(query, [chunk_id for chunk_id, _ in candidates])
        ordered = [replace(hits[cid], score=score) for cid, score in candidates if cid in hits]
        try:
            return await self._reranker.rerank(query.text, ordered, top_k)
        except RerankUnavailableError as exc:
            # Arama durmaz, RRF sırasıyla döner (RR K2); içerik değil yalnızca hata türü
            log.warning("search.rerank_failed", extra={"tenant_id": str(query.tenant_id), "reason": str(exc)})
            metrics.SEARCH_RERANK_FAILURES.inc()
            return ordered[:top_k]
