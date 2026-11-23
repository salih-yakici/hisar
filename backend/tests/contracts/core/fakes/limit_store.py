"""core sözleşme sahtesi: `FakeLimitStore` (paket: `tests/contracts/core/fakes/__init__.py`)."""
from __future__ import annotations


class FakeLimitStore:
    """LimitStore: kuruma özel değerler + gerçek depo gibi `limit.changed` denetim kaydı."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self) -> dict:
        overrides = getattr(self._w, "limit_overrides", None)
        if overrides is None:
            self._w.limit_overrides = overrides = {}
        return overrides.setdefault(self._t, {})

    async def overrides(self, tenant_id):
        return dict(self._mine())

    async def save(self, tenant_id, limit, old, new, actor, reason):
        self._mine()[limit] = new
        self._w.audit.append((self._t, "limit.changed", limit.value, {"old": old, "new": new, "by": actor,
                                                                      "reason": reason}))

    async def remove(self, tenant_id, limit, old, new, actor, reason):
        self._mine().pop(limit, None)
        self._w.audit.append((self._t, "limit.changed", limit.value, {"old": old, "new": new, "by": actor,
                                                                      "reason": reason, "reset": True}))
