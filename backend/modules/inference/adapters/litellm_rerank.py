"""`RerankGateway`'in LiteLLM uygulaması: `/v1/rerank` (Cohere biçimi), `reranker` rolünün adı (ANAYASA §7.5).
rag-service kullanır; anahtar çağırandan gelir (kurum anahtarı, RR K1); içerik loglanmaz."""
from __future__ import annotations

import httpx

from modules.inference.contract import RerankUnavailable


class LiteLLMRerank:
    def __init__(self, http: httpx.AsyncClient, key: str, model: str, timeout_s: float) -> None:
        """`model`: katalogdaki `reranker` rolünün dışarıya görünen adı."""
        self._http, self._key, self._model, self._timeout = http, key, model, timeout_s

    async def rerank(self, query: str, documents: list[str]) -> list[float]:
        if not documents:
            return []
        try:
            response = await self._http.post(
                "/v1/rerank", headers={"Authorization": f"Bearer {self._key}"}, timeout=self._timeout,
                json={"model": self._model, "query": query, "documents": documents, "top_n": len(documents),
                      "return_documents": False},
            )
        except httpx.HTTPError as exc:
            raise RerankUnavailable(type(exc).__name__) from None
        if response.status_code >= 400:
            raise RerankUnavailable(f"HTTP {response.status_code}")
        scores: list[float | None] = [None] * len(documents)
        try:
            for r in response.json()["results"]:
                scores[int(r["index"])] = float(r["relevance_score"])
        except (ValueError, KeyError, IndexError, TypeError):
            raise RerankUnavailable("beklenmeyen cevap") from None
        if any(s is None for s in scores):
            raise RerankUnavailable("eksik puan")
        return scores  # type: ignore[return-value]
