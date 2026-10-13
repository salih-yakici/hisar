"""TenantDirectory'nin Postgres uygulaması: yalnızca kimlik listesi (göç 0009, SECURITY DEFINER `tenant_ids()`)."""
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


class PgTenantIds:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def tenant_ids(self) -> list[UUID]:
        async with self._sessions() as s:
            return list((await s.execute(text("SELECT tenant_ids()"))).scalars())
