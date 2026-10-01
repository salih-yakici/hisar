from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session


class DbTenantGuard:
    """TenantGuard: kiracı bağlamında tenants satırı (RLS; yoksa veya etkin değilse False)."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def is_active(self, tenant_id: UUID) -> bool:
        async with tenant_session(self._sessions, tenant_id) as s:
            status = (await s.execute(
                text("SELECT status FROM tenants WHERE id = :t"), {"t": tenant_id}
            )).scalar_one_or_none()
        return status == "active"
