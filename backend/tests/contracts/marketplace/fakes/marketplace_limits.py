"""marketplace sözleşme sahtesi: `FakeMarketplaceLimits` (paket: `tests/contracts/marketplace/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.limits import Limit


class FakeMarketplaceLimits:
    """`TenantLimits` (pazaryerinin okuduğu üç kısıt): pazaryeri açık / kapalı, kurulum sınırı, grup sınırı."""

    def __init__(self, enabled: int = 1, cap: int = 20) -> None:
        self.values = {Limit.MARKETPLACE_ENABLED: enabled, Limit.INSTALLATIONS_PER_TENANT: cap,
                       Limit.RESOURCE_GROUPS_MAX: 20}

    async def get(self, tenant_id, limit):
        return self.values[limit]
