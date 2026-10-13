"""Embedder: amaç etiketli gömme (inference `EmbeddingGateway`); sistem indeksleme anahtarı (docs/05)."""
from __future__ import annotations

from uuid import UUID

from modules.inference.contract import EmbeddingGateway, Model


class LiteLLMEmbedder:
    def __init__(self, embeddings: EmbeddingGateway, model: Model) -> None:
        """Gömme `embeddings` ile (model adı, anahtar, boyut orada bağlı); `model.key` (önekten bağımsız, ör.
        "bge-m3") parçaya yazılır — önek değişince yeniden indeksleme gerekmez (chunks.embedding_model, ADR-011)."""
        self._embeddings, self.model = embeddings, model.key

    async def embed_questions(self, texts: list[str], tenant_id: UUID) -> list[list[float]]:
        """Soru konuları (ADR-033): maskeli sorular; harcama etiketi ayrı amaçla."""
        metadata = {"tenant_id": str(tenant_id), "purpose": "question_topics"}
        return await self._embeddings.embed(texts, metadata)

    async def embed_tools(self, texts: list[str], tenant_id: UUID) -> list[list[float]]:
        """Araç kataloğu (ADR-048): araç açıklamaları; harcama etiketi ayrı amaçla."""
        metadata = {"tenant_id": str(tenant_id), "purpose": "tool_catalog"}
        return await self._embeddings.embed(texts, metadata)

    async def embed(self, texts: list[str], tenant_id: UUID, document_id: UUID) -> list[list[float]]:
        metadata = {"tenant_id": str(tenant_id), "document_id": str(document_id), "purpose": "ingest"}
        return await self._embeddings.embed(texts, metadata)
