"""Süreli, üst sınırlı bellek önbelleği (KS inceleme): takım → kurum, profil + taban, ajan tarafında kural kümesi.
Okurken süresi geçen kayıt silinir; yazarken sınır doluysa önce süresi geçenler, hâlâ doluysa en eski kayıt atılır
(sınırsız büyüme yok). Değer `None` olabilir ("bulunamadı" da önbellekte): `get` isabette tek öğeli demet döner."""
from __future__ import annotations

import time
from collections.abc import Callable, Hashable

CACHE_MAX_ENTRIES = 10_000       # süreç başına kayıt üst sınırı (kurum × profil; bugün yüzlerce)


class ExpiringCache[K: Hashable, V]:
    def __init__(self, ttl_s: float, clock: Callable[[], float] = time.monotonic,
                 max_entries: int = CACHE_MAX_ENTRIES) -> None:
        self._ttl, self._clock, self._max = ttl_s, clock, max_entries
        self._items: dict[K, tuple[V, float]] = {}

    def get(self, key: K) -> tuple[V] | None:
        found = self._items.get(key)
        if found is None:
            return None
        if self._clock() - found[1] >= self._ttl:
            del self._items[key]
            return None
        return (found[0],)

    def put(self, key: K, value: V) -> None:
        now = self._clock()
        self._items.pop(key, None)                     # yeniden yazılan kayıt en yeni sıraya geçer
        if len(self._items) >= self._max:
            self._items = {k: v for k, v in self._items.items() if now - v[1] < self._ttl}
            while len(self._items) >= self._max:
                del self._items[next(iter(self._items))]
        self._items[key] = (value, now)

    def __len__(self) -> int:
        return len(self._items)
