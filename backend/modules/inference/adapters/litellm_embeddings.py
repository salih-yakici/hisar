"""`EmbeddingGateway`'in LiteLLM uygulaması: `/v1/embeddings`, `embedding` rolünün adı (ANAYASA §7.5).
ingest-worker ve rag-service ortak kullanır; anahtar çağırandan gelir (sistem anahtarı, docs/05); içerik loglanmaz."""
from __future__ import annotations

from http import HTTPStatus

import httpx

from modules.inference.contract import EmbeddingUnavailableError


class LiteLLMEmbeddings:
    def __init__(self, http: httpx.AsyncClient, key: str, model: str, dimensions: int) -> None:
        """`model`: katalogdaki `embedding` rolünün dışarıya görünen adı."""
        self._http, self._key, self._model, self._dims = http, key, model, dimensions

    async def embed(self, texts: list[str], metadata: dict[str, str]) -> list[list[float]]:
        try:
            response = await self._http.post(
                "/v1/embeddings",
                headers={"Authorization": f"Bearer {self._key}"},
                # metadata.tenant_id: maliyet atfı (ADR-009 istisnası, docs/05)
                json={"model": self._model, "input": texts, "metadata": metadata},
            )
        except httpx.HTTPError as exc:
            raise EmbeddingUnavailableError(type(exc).__name__) from None
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            raise EmbeddingUnavailableError(f"HTTP {response.status_code}")
        data = sorted(response.json()["data"], key=lambda d: d["index"])
        vectors = [d["embedding"] for d in data]
        if len(vectors) != len(texts) or any(len(v) != self._dims for v in vectors):
            raise RuntimeError(f"gömme boyutu beklenmiyor (beklenen {self._dims}); ADR-011 geçiş yolu")
        return vectors
