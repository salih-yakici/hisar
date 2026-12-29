"""Süreç içi kapı: Redis'siz kurulum (tek kopya) ve testler; çok kopyada `adapters/redis_gate.py`."""
from __future__ import annotations

import secrets
import time
import uuid
from collections import defaultdict
from collections.abc import Callable

from modules.harness.domain.gate import LEASE_S


class ConcurrencyGate:
    """Kiracı başına eşzamanlı ajan (agent_concurrency), süreç içi. Çok kopyada Redis karşılığı kullanılır
    (adapters/redis_gate.py, ADR-048); arayüz ve kira davranışı aynı (ports.Gate, DZ3 A2): kimlikli kira, tazelenmeyen
    kira `LEASE_S` sonra düşer, çıkış yalnızca kendi kirasını siler."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._leases: dict[uuid.UUID, dict[str, float]] = defaultdict(dict)   # kira → son tazeleme
        self._waiting: dict[uuid.UUID, list[str]] = defaultdict(list)    # sıra (ADR-087): ilk gelen ilk girer

    def _live(self, tenant_id: uuid.UUID) -> dict[str, float]:
        leases, cutoff = self._leases[tenant_id], self._clock() - LEASE_S
        for lease in [k for k, beat in leases.items() if beat <= cutoff]:
            del leases[lease]
        return leases

    def _add(self, tenant_id: uuid.UUID, limit: int, lease: str) -> bool:
        leases = self._live(tenant_id)
        if len(leases) >= limit:
            return False
        leases[lease] = self._clock()
        return True

    async def enter(self, tenant_id: uuid.UUID, limit: int) -> str | None:
        lease = secrets.token_hex(8)
        return lease if self._add(tenant_id, limit, lease) else None

    async def join(self, tenant_id: uuid.UUID, limit: int, ticket: str) -> int:
        waiting = self._waiting[tenant_id]
        if ticket not in waiting:
            waiting.append(ticket)
        rank, free = waiting.index(ticket), limit - len(self._live(tenant_id))
        if rank < free and self._add(tenant_id, limit, ticket):
            waiting.remove(ticket)
            return 0
        return rank - max(free, 0) + 1

    async def cancel(self, tenant_id: uuid.UUID, ticket: str) -> None:
        if ticket in self._waiting[tenant_id]:
            self._waiting[tenant_id].remove(ticket)

    async def renew(self, tenant_id: uuid.UUID, lease: str) -> bool:
        leases = self._live(tenant_id)
        if lease not in leases:
            return False
        leases[lease] = self._clock()
        return True

    async def leave(self, tenant_id: uuid.UUID, lease: str) -> None:
        self._leases[tenant_id].pop(lease, None)
