"""apps.agent_service port'larının test sahteleri (ANAYASA §9: sahteler port sözleşmesine uyar)."""
from uuid import UUID

from hisar_core.limits import Limit


class FakeTenantLimits:
    """TenantLimits: varsayılan + kiracı bazında elle verilen değerler."""

    DEFAULTS = {Limit.REQUEST_OUTPUT_TOKENS: 8000, Limit.REQUEST_INPUT_TOKENS: 100000, Limit.CHAT_HISTORY_TOKENS: 12000,
                Limit.AGENT_PROTOCOL_PAGE_MAX: 100, Limit.THREADS_PER_KEY: 1000}

    def __init__(self, per_tenant: dict[UUID, dict[Limit, int]] | None = None) -> None:
        self._per_tenant = per_tenant or {}

    async def get(self, tenant_id: UUID, limit: Limit) -> int:
        return self._per_tenant.get(tenant_id, {}).get(limit, self.DEFAULTS[limit])


class FakeTenantGuard:
    """TenantGuard: her kiracının takımı `team-<tenant_id>`; `inactive` askıda, `unknown` yok."""

    def __init__(self) -> None:
        self.inactive: set[UUID] = set()
        self.unknown: set[UUID] = set()

    async def binding(self, tenant_id: UUID) -> tuple[str, str | None] | None:
        if tenant_id in self.unknown:
            return None
        return ("suspended" if tenant_id in self.inactive else "active", f"team-{tenant_id}")


def checkpoints_of(saver):
    """Koşucunun checkpointer fabrikası (kiracı → saver, async; ADR-064) testte sabit bir saver'la."""
    async def factory(tenant_id):
        return saver
    return factory
