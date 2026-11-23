"""inference sözleşme sahtesi: `FakeRerankGateway` (paket: `tests/contracts/inference/fakes/__init__.py`)."""
from __future__ import annotations

import re
from collections.abc import Callable

from modules.inference.contract import RerankUnavailableError

_WORD = re.compile(r"\w+")


class FakeRerankGateway:
    """`RerankGateway` (gerçeği `LiteLLMRerank`): puan girdi sırasıyla; varsayılan puan sorguyla ortak kelime oranı
    (ilgili doküman yüksek), `score(sorgu, sıra, doküman)` ya da sabit `scores` verilebilir; doküman yoksa çağrı
    yok, boş liste; `down` ise RerankUnavailableError. Son dokümanlar `documents`'ta."""

    def __init__(self, scores: list[float] | None = None, down: bool = False,
                 score: Callable[[str, int, str], float] | None = None) -> None:
        self.scores, self.down, self.score, self.documents = scores, down, score, None

    async def rerank(self, query, documents):
        if not documents:
            return []
        self.documents = documents
        if self.down:
            raise RerankUnavailableError("HTTP 503")
        if self.scores is not None:
            return list(self.scores)
        if self.score is not None:
            return [self.score(query, i, d) for i, d in enumerate(documents)]
        words = set(_WORD.findall(query.casefold()))
        return [len(words & set(_WORD.findall(d.casefold()))) / max(1, len(words)) for d in documents]
