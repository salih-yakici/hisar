"""SandboxDomains: kurumun sandbox ağ izin listesi (göç 0046, RLS, ANAYASA §7.1)."""
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session


class DbSandboxDomains:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def list(self, tenant_id: UUID) -> tuple[str, ...]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(text(
                "SELECT domain FROM tenant_sandbox_domains WHERE tenant_id = :t ORDER BY domain"),
                {"t": tenant_id})).scalars().all()
        return tuple(rows)
