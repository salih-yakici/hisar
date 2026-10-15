"""QueryEmbedder: sorgu gömmesi, embedding'e kısıtlı sistem anahtarıyla (docs/05); gömme inference sözleşmesiyle."""
from __future__ import annotations

from uuid import UUID

from modules.inference.contract import EmbeddingGateway


class LiteLLMQueryEmbedder:
    def __init__(self, embeddings: EmbeddingGateway) -> None:
        self._embeddings = embeddings

    async def embed_query(self, text: str, tenant_id: UUID) -> list[float]:
        metadata = {"tenant_id": str(tenant_id), "purpose": "search"}
        return (await self._embeddings.embed([text], metadata))[0]
