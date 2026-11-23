"""Bekleme ifadelerinin kurum başına süreç önbelleği (koşu ve görüşme bileti)."""
from __future__ import annotations

import time
from collections.abc import Callable
from uuid import UUID

from modules.studio.contract import WaitPhrase
from modules.studio.domain.wait_phrases import merge
from modules.studio.ports import TenantWaitPhraseStore


class CachedWaitPhrases:
    """Koşu (harness) ve görüşme bileti her istekte veritabanına gitmesin: kurum başına `ttl_s` saniyelik önbellek."""

    def __init__(self, store: TenantWaitPhraseStore, ttl_s: float = 60.0,
                 clock: Callable[[], float] | None = None) -> None:
        self._store, self._ttl, self._clock = store, ttl_s, clock or time.monotonic
        self._cache: dict[UUID, tuple[float, dict[str, WaitPhrase]]] = {}

    async def effective(self, tenant_id: UUID) -> dict[str, WaitPhrase]:
        now = self._clock()
        hit = self._cache.get(tenant_id)
        if hit and now - hit[0] < self._ttl:
            return hit[1]
        own = {k: (st, ph) for k, (st, ph, _) in (await self._store.own(tenant_id)).items()}
        phrases = merge(await self._store.central(), own)
        self._cache[tenant_id] = (now, phrases)
        return phrases
