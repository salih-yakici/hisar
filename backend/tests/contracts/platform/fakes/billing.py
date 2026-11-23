"""platform sözleşme sahtesi: `FakeBilling` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations


class FakeBilling:
    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    async def get(self):
        from modules.platform.domain.billing import Billing
        return getattr(self._w, "billing", {}).get(self._t, Billing())
