"""Reranker stratejileri. Yerelde yeniden sıralayıcı yok (docs/04); sunucudaki LiteLLM uygulaması 1.9'da."""
from __future__ import annotations

from modules.knowledge.domain.search import Hit


class NoReranker:
    """RRF sırasını olduğu gibi döndürür. Başlangıçta bir kez uyarı loglanır (main.py)."""

    async def rerank(self, text: str, hits: list[Hit], top_k: int) -> list[Hit]:
        return hits[:top_k]
