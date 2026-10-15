"""Ağırlıklı reciprocal rank fusion (docs/06): skor normalize etmeden sıralamaları birleştirir."""
from __future__ import annotations

from collections.abc import Hashable, Sequence

RRF_K = 60


def rrf[T: Hashable](rankings: Sequence[Sequence[T]], weights: Sequence[float] | None = None,
                     k: int = RRF_K) -> list[tuple[T, float]]:
    """score(d) = Σ w_i / (k + rank_i(d)), rank 1'den başlar. Eşitlikte ilk görülen önde (kararlı)."""
    weights = weights or [1.0] * len(rankings)
    scores: dict[T, float] = {}
    for ranking, weight in zip(rankings, weights, strict=True):
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + weight / (k + rank)
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
