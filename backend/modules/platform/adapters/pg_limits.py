"""TenantLimits'in Postgres uygulaması: kiracı bağlamında limits tablosu + platform varsayılanı (docs/11)."""
from collections.abc import Mapping
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.limits import Limit, LimitsService
from hisar_core.limits.pg_store import PgLimitStore


class PgTenantLimits:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], defaults: Mapping[Limit, int]) -> None:
        self._sessions, self._defaults = sessions, defaults

    async def get(self, tenant_id: UUID, limit: Limit) -> int:
        async with tenant_session(self._sessions, tenant_id) as s:
            return await LimitsService(self._defaults, PgLimitStore(s)).get(tenant_id, limit)

    async def effective(self, tenant_id: UUID) -> Mapping[Limit, int]:
        async with tenant_session(self._sessions, tenant_id) as s:
            return await LimitsService(self._defaults, PgLimitStore(s)).effective(tenant_id)
