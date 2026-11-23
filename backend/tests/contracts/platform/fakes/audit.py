"""platform sözleşme sahtesi: `FakeAudit` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from tests.contracts.core.fakes import now

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeAudit:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def append(self, action, resource=None, detail=None, actor_type="system", user_id=None) -> None:
        assert actor_type in ("user", "assistant", "system"), f"audit_log CHECK (göç 0001): {actor_type}"
        self._w.audit.append((self._t, action, resource, detail or {}))
        self._w.audit_users[len(self._w.audit) - 1] = user_id

    async def history(self, actions, *, user=None, names=(), since=None, before=None, limit=50):
        from modules.platform.domain.access_history import AuditRow
        out = []
        for i in range(len(self._w.audit) - 1, -1, -1):
            t, action, resource, detail = self._w.audit[i]
            row_id = i + 1
            if t != self._t or action not in actions or (before is not None and row_id >= before):
                continue
            if user is not None and str(user) not in (resource, detail.get("user")):
                continue
            if names and resource not in names and detail.get("via") not in names:
                continue
            out.append(AuditRow(row_id, now(), action, self._w.audit_users.get(i), resource, detail))
            if len(out) >= limit:
                break
        return out

    async def recent(self, limit, exclude_prefixes=()):
        mine = [a for t, a, _, _ in self._w.audit if t == self._t and not a.startswith(tuple(exclude_prefixes))]
        return [(a, now()) for a in reversed(mine)][:limit]
