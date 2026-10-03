from collections.abc import Mapping
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.limits import Limit, LimitsService
from hisar_core.limits.pg_store import PgLimitStore


class DbTenantLimits:
    """TenantLimits port'u: kiracı bağlamında limits tablosu + platform varsayılanı."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession], defaults: Mapping[Limit, int]) -> None:
        self._sessions, self._defaults = sessions, defaults

    async def get(self, tenant_id: UUID, limit: Limit) -> int:
        async with tenant_session(self._sessions, tenant_id) as s:
            return await LimitsService(self._defaults, PgLimitStore(s)).get(tenant_id, limit)
