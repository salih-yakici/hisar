from typing import Protocol
from uuid import UUID

from hisar_core.limits.catalog import Limit


class LimitStore(Protocol):
    """Kiracıya özel değerler. Uygulama tenant_session içinde çalışır (RLS)."""

    async def overrides(self, tenant_id: UUID) -> dict[Limit, int]: ...

    async def save(
        self, tenant_id: UUID, limit: Limit, old: int, new: int, actor: str, reason: str
    ) -> None:
        """Değeri yazar VE audit_log kaydını aynı işlemde düşer."""
        ...

    async def remove(self, tenant_id: UUID, limit: Limit, old: int, new: int, actor: str, reason: str) -> None:
        """Kiracı satırını siler (varsayılana döner) VE audit_log kaydını aynı işlemde düşer."""
        ...
