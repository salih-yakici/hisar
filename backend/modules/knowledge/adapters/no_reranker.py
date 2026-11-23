"""`RERANKER=none` (docs/06 › Arama 5. adım): yerel (Ollama'da yeniden sıralayıcı yok, docs/04)."""
from __future__ import annotations

from modules.knowledge.domain.search import Hit


class NoReranker:
    """RRF sırasını olduğu gibi döndürür. Başlangıçta bir kez uyarı loglanır (main.py)."""

    async def rerank(self, text: str, hits: list[Hit], top_k: int) -> list[Hit]:
        return hits[:top_k]
