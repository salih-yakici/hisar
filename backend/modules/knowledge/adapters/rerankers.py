"""Reranker stratejileri (docs/06 › Arama 5. adım). `RERANKER=none`: yerel (Ollama'da yeniden sıralayıcı yok,
docs/04); `litellm`: sunucu, `reranker` rolü çağıranın anahtarıyla (RR)."""
from __future__ import annotations

from dataclasses import replace

from modules.inference.contract import RerankGateway
from modules.knowledge.domain.search import Hit


class NoReranker:
    """RRF sırasını olduğu gibi döndürür. Başlangıçta bir kez uyarı loglanır (main.py)."""

    async def rerank(self, text: str, hits: list[Hit], top_k: int) -> list[Hit]:
        return hits[:top_k]


class GatewayReranker:
    """Adayları modelin ilgililik puanına göre yeniden dizer; puan `Hit.score`'a yazılır. Hata RerankUnavailable
    (arama servisi RRF sırasına düşer, RR K2)."""

    def __init__(self, gateway: RerankGateway) -> None:
        self._gateway = gateway

    async def rerank(self, text: str, hits: list[Hit], top_k: int) -> list[Hit]:
        scores = await self._gateway.rerank(text, [h.content for h in hits])
        # Eşit puanda RRF sırası korunur (sorted kararlı)
        ranked = sorted(zip(hits, scores, strict=True), key=lambda pair: -pair[1])
        return [replace(hit, score=score) for hit, score in ranked[:top_k]]
