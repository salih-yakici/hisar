"""`RerankGateway`'in LiteLLM uygulaması: `/v1/rerank` (Cohere biçimi), `reranker` rolünün adı (ANAYASA §7.5).
rag-service kullanır; anahtar çağırandan gelir (kurum anahtarı, RR K1); içerik loglanmaz."""
from __future__ import annotations

from http import HTTPStatus

import httpx

from modules.inference.contract import RerankUnavailableError


class LiteLLMRerank:
    def __init__(self, http: httpx.AsyncClient, key: str, model: str, timeout_s: float,
                 query_format: str = "{query}", document_format: str = "{document}") -> None:
        """`model`: katalogdaki `reranker` rolünün dışarıya görünen adı. Biçimler modelin talimat şablonu
        (`models.toml` rerank_query / rerank_document; yoksa metin olduğu gibi)."""
        self._http, self._key, self._model, self._timeout = http, key, model, timeout_s
        self._query_format, self._document_format = query_format, document_format

    async def rerank(self, query: str, documents: list[str]) -> list[float]:
        if not documents:
            return []
        try:
            response = await self._http.post(
                "/v1/rerank", headers={"Authorization": f"Bearer {self._key}"}, timeout=self._timeout,
                json={"model": self._model, "query": self._query_format.replace("{query}", query),
                      "documents": [self._document_format.replace("{document}", d) for d in documents],
                      "top_n": len(documents), "return_documents": False},
            )
        except httpx.HTTPError as exc:
            raise RerankUnavailableError(type(exc).__name__) from None
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            raise RerankUnavailableError(f"HTTP {response.status_code}")
        scores: list[float | None] = [None] * len(documents)
        try:
            for r in response.json()["results"]:
                scores[int(r["index"])] = float(r["relevance_score"])
        except (ValueError, KeyError, IndexError, TypeError):
            raise RerankUnavailableError("beklenmeyen cevap") from None
        complete = [s for s in scores if s is not None]
        if len(complete) != len(scores):
            raise RerankUnavailableError("eksik puan")
        return complete
