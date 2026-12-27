"""harness sözleşme sahtesi: `FakeActions` (paket: `tests/contracts/harness/fakes/__init__.py`)."""
from __future__ import annotations


class FakeActions:
    """ActionApprovalRepository (KK-B): `world.actions` (kiracı) → işlem kimliği → FourEyesAction."""

    def __init__(self, world, tenant_id) -> None:
        self._rows = world.__dict__.setdefault("actions", {}).setdefault(tenant_id, {})
        self.unknown = world.__dict__.setdefault("unknown_actions", set())
        self._rows_w = world.__dict__.setdefault("write_counts", {}).setdefault(tenant_id, {})

    async def get(self, action_id, *, lock=False):
        return self._rows.get(action_id)

    async def unknown_before(self, action, dedupe_h):
        return action.id in self.unknown

    async def set_request(self, action_id, request_id):
        from dataclasses import replace
        self._rows[action_id] = replace(self._rows[action_id], second_request=request_id)

    async def write_counts(self, start, end):
        return self._rows_w.get("writes", {}), self._rows_w.get("auto", 0)

    async def approve_second(self, action_id, by):
        from dataclasses import replace
        from datetime import UTC, datetime
        self._rows[action_id] = replace(self._rows[action_id], second_by=by, second_at=datetime.now(UTC))
