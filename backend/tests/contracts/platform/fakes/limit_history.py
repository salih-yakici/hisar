"""platform sözleşme sahtesi: `FakeLimitHistory` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from tests.contracts.core.fakes import now


class FakeLimitHistory:
    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    async def recent(self, limit):
        rows = [{"key": r, "detail": d, "created_at": now()} for t, a, r, d in self._w.audit
                if t == self._t and a == "limit.changed"]
        return list(reversed(rows))[:limit]
