from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session


class PgTenantGuard:
    """TenantGuard'ın Postgres uygulaması: kiracı bağlamında tenants satırı (RLS)."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def binding(self, tenant_id: UUID) -> tuple[str, str | None] | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(
                text("SELECT status, litellm_team_id FROM tenants WHERE id = :t"), {"t": tenant_id}
            )).first()
        return (row.status, row.litellm_team_id) if row else None

    async def tenant_of_team(self, team_id: str) -> UUID | None:
        """`tenants` RLS'li: kimlik listesi (göç 0009, SECURITY DEFINER `tenant_ids()`) üzerinden her kurum kendi
        bağlamında okunur; RLS atlanmaz, yeni veritabanı işlevi gerekmez."""
        async with self._sessions() as s:
            ids: list[UUID] = list((await s.execute(text("SELECT tenant_ids()"))).scalars())
        for tenant_id in ids:
            found = await self.binding(tenant_id)
            if found is not None and found[1] == team_id:
                return tenant_id
        return None
