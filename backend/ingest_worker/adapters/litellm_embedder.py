"""Embedder'ın LiteLLM uygulaması: `embedding` takma adı (kural 3), sistem indeksleme anahtarı (ADR-009)."""
from __future__ import annotations

from uuid import UUID

import httpx

from ingest_worker.ports import EmbeddingUnavailable


class LiteLLMEmbedder:
    def __init__(self, http: httpx.AsyncClient, key: str, model_name: str, dimensions: int) -> None:
        self._http, self._key, self.model, self._dims = http, key, model_name, dimensions

    async def embed(self, texts: list[str], tenant_id: UUID, document_id: UUID) -> list[list[float]]:
        try:
            response = await self._http.post(
                "/v1/embeddings",
                headers={"Authorization": f"Bearer {self._key}"},
                # metadata.tenant_id: maliyet atfı (ADR-009 istisnası, docs/05). İçerik loglanmaz (ADR-005).
                json={"model": "embedding", "input": texts,
                      "metadata": {"tenant_id": str(tenant_id), "document_id": str(document_id), "purpose": "ingest"}},
            )
        except httpx.HTTPError as exc:
            raise EmbeddingUnavailable(type(exc).__name__) from None
        if response.status_code >= 400:
            raise EmbeddingUnavailable(f"HTTP {response.status_code}")
        data = sorted(response.json()["data"], key=lambda d: d["index"])
        vectors = [d["embedding"] for d in data]
        if len(vectors) != len(texts) or any(len(v) != self._dims for v in vectors):
            raise RuntimeError(f"gömme boyutu beklenmiyor (beklenen {self._dims}); ADR-011 geçiş yolu")
        return vectors
