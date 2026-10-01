from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from portal_api.domain.tenant import Tenant, TenantStatus


class PgTenantRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._tenant_id = session, tenant_id

    async def get(self) -> Tenant | None:
        row = (await self._s.execute(
            text("SELECT id, name, slug, status FROM tenants WHERE id = :t"), {"t": self._tenant_id}
        )).first()
        return Tenant(row.id, row.name, row.slug, TenantStatus(row.status)) if row else None
