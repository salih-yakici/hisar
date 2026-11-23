"""Reranker (docs/06 › Arama 5. adım), `RERANKER=litellm`: sunucu, `reranker` rolü çağıranın anahtarıyla (RR).
Yerelde `no_reranker.py`."""
from __future__ import annotations

from dataclasses import replace

from modules.inference.contract import RerankGateway
from modules.knowledge.domain.search import Hit


class GatewayReranker:
    """Adayları modelin ilgililik puanına göre yeniden dizer; puan `Hit.score`'a yazılır. Hata RerankUnavailableError
    (arama servisi RRF sırasına düşer, RR K2)."""

    def __init__(self, gateway: RerankGateway) -> None:
        self._gateway = gateway

    async def rerank(self, text: str, hits: list[Hit], top_k: int) -> list[Hit]:
        scores = await self._gateway.rerank(text, [h.content for h in hits])
        # Eşit puanda RRF sırası korunur (sorted kararlı)
        ranked = sorted(zip(hits, scores, strict=True), key=lambda pair: -pair[1])
        return [replace(hit, score=score) for hit, score in ranked[:top_k]]
