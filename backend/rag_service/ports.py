"""rag-service'in dış bağımlılıkları (ANAYASA §4). Servisler yalnızca bunları bilir."""
from __future__ import annotations

from typing import Protocol
from uuid import UUID

from hisar_core.limits import Limit
from rag_service.domain.search import Hit, RankList, SearchQuery


class QueryEmbedder(Protocol):
    async def embed_query(self, text: str, tenant_id: UUID) -> list[float]:
        """Hata: EmbeddingUnavailable (hisar_core.embeddings)."""
        ...


class ChunkIndex(Protocol):
    """Her çağrı kiracı, koleksiyon, is_active ve iki ACL (koleksiyon + parça) ile süzülür.
    Bu süzgeç uygulamanın tercihi değil, portun sözleşmesidir (docs/06 › Filtreler)."""

    async def ranked(self, query: SearchQuery, vector: list[float] | None, per_list: int) -> dict[RankList, list[UUID]]:
        ...

    async def load(self, query: SearchQuery, chunk_ids: list[UUID]) -> dict[UUID, Hit]: ...


class Reranker(Protocol):
    async def rerank(self, text: str, hits: list[Hit], top_k: int) -> list[Hit]: ...


class TenantLimits(Protocol):
    async def get(self, tenant_id: UUID, limit: Limit) -> int: ...
