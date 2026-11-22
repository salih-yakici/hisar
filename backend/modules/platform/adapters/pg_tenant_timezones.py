"""`TenantTimezones`'ın Postgres uygulaması (DZ3 A5): kurumun saat dilimi kurum işlemi dışındaki tüketiciler için
(harness ajan koşusu, voice toplu iş). Kendi kısa kiracı işlemi; RLS + açık tenant_id. Boşsa kurulum varsayılanı."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.platform.adapters.pg_tenants import PgTenantRepository


class PgTenantTimezones:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def timezone(self, tenant_id: UUID) -> str:
        async with tenant_session(self._sessions, tenant_id) as session:
            return await PgTenantRepository(session, tenant_id).timezone()
