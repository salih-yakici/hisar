"""voice sözleşme sahtesi: `FakeDesignCandidates` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations

from datetime import UTC, datetime


class FakeDesignCandidates:
    def __init__(self):
        self.rows: dict = {}                     # (tenant, id) → (anahtar, saniye, zaman)

    async def add(self, tenant_id, candidate_id, sample_key, seconds, actor):
        self.rows[(tenant_id, candidate_id)] = (sample_key, seconds, datetime.now(UTC))

    async def get(self, tenant_id, candidate_id, newer_than):
        row = self.rows.get((tenant_id, candidate_id))
        return (row[0], row[1]) if row and row[2] > newer_than else None

    async def count_since(self, tenant_id, since):
        return sum(1 for (t, _), r in self.rows.items() if t == tenant_id and r[2] > since)

    async def drop(self, tenant_id, candidate_id):
        self.rows.pop((tenant_id, candidate_id), None)

    async def expired(self, tenant_id, older_than):
        return [(i, r[0]) for (t, i), r in self.rows.items() if t == tenant_id and r[2] <= older_than]
