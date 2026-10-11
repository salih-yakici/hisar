"""Embedder'ın LiteLLM uygulaması: sistem indeksleme anahtarı (ADR-009 istisnası, docs/05)."""
from __future__ import annotations

from uuid import UUID

import httpx

from hisar_core.embeddings import embed
from hisar_core.models import Model


class LiteLLMEmbedder:
    def __init__(self, http: httpx.AsyncClient, key: str, model: Model, dimensions: int) -> None:
        """`model.name` LiteLLM'e gider; `model.key` (önekten bağımsız, ör. "bge-m3") parçaya yazılır —
        önek değişince yeniden indeksleme gerekmez (chunks.embedding_model, ADR-011)."""
        self._http, self._key, self._name, self.model, self._dims = http, key, model.name, model.key, dimensions

    async def embed_questions(self, texts: list[str], tenant_id: UUID) -> list[list[float]]:
        """Soru konuları (ADR-033): maskeli sorular; harcama etiketi ayrı amaçla."""
        metadata = {"tenant_id": str(tenant_id), "purpose": "question_topics"}
        return await embed(self._http, self._key, texts, metadata, self._dims, model=self._name)

    async def embed_tools(self, texts: list[str], tenant_id: UUID) -> list[list[float]]:
        """Araç kataloğu (ADR-048): araç açıklamaları; harcama etiketi ayrı amaçla."""
        metadata = {"tenant_id": str(tenant_id), "purpose": "tool_catalog"}
        return await embed(self._http, self._key, texts, metadata, self._dims, model=self._name)

    async def embed(self, texts: list[str], tenant_id: UUID, document_id: UUID) -> list[list[float]]:
        metadata = {"tenant_id": str(tenant_id), "document_id": str(document_id), "purpose": "ingest"}
        return await embed(self._http, self._key, texts, metadata, self._dims, model=self._name)
