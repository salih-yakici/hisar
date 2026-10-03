"""Embedder'ın LiteLLM uygulaması: sistem indeksleme anahtarı (ADR-009 istisnası, docs/05)."""
from __future__ import annotations

from uuid import UUID

import httpx

from hisar_core.embeddings import embed


class LiteLLMEmbedder:
    def __init__(self, http: httpx.AsyncClient, key: str, model_name: str, dimensions: int) -> None:
        self._http, self._key, self.model, self._dims = http, key, model_name, dimensions

    async def embed(self, texts: list[str], tenant_id: UUID, document_id: UUID) -> list[list[float]]:
        metadata = {"tenant_id": str(tenant_id), "document_id": str(document_id), "purpose": "ingest"}
        return await embed(self._http, self._key, texts, metadata, self._dims)
