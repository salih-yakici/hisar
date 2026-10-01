"""agent_service port'larının test sahteleri (docs/14: sahteler port sözleşmesine uyar)."""
from uuid import UUID

from hisar_core.limits import Limit


class FakeTenantLimits:
    """TenantLimits: varsayılan + kiracı bazında elle verilen değerler."""

    DEFAULTS = {Limit.REQUEST_OUTPUT_TOKENS: 8000}

    def __init__(self, per_tenant: dict[UUID, dict[Limit, int]] | None = None) -> None:
        self._per_tenant = per_tenant or {}

    async def get(self, tenant_id: UUID, limit: Limit) -> int:
        return self._per_tenant.get(tenant_id, {}).get(limit, self.DEFAULTS[limit])


class FakeTenantGuard:
    """TenantGuard: varsayılan herkes etkin; `inactive` kümesindekiler değil."""

    def __init__(self, inactive: set[UUID] | None = None) -> None:
        self.inactive = inactive or set()

    async def is_active(self, tenant_id: UUID) -> bool:
        return tenant_id not in self.inactive
