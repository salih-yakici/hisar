"""Kurum kaydının varlığı (GR K9 süpürücüsü, security koşul 6): conversations'ın `TenantPresence` portu platformun
kiracı deposuyla, kurumun kendi RLS bağlamında okunur (durumdan bağımsız; tablo yalnızca platform adaptöründen)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.platform.adapters.pg_tenants import PgTenantRepository


class PgTenantPresence:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def exists(self, tenant_id: UUID) -> bool:
        async with tenant_session(self._sessions, tenant_id) as s:
            return await PgTenantRepository(s, tenant_id).get() is not None
