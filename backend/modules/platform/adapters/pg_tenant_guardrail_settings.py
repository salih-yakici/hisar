"""`TenantGuardrailSettings`'ın Postgres uygulaması (ADR-100, GS 1b): kurumun koruma kuralı ayarı kurum işlemi
dışındaki okuyucular için (voice-worker: görüşme sonucunun metin alanlarını maskeleme). Kendi kısa kiracı işlemi;
RLS + açık tenant_id (`PgGuardrailRepository`)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.platform.adapters.pg_guardrails import PgGuardrailRepository
from modules.platform.contract import GuardrailSettings


class PgTenantGuardrailSettings:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def settings(self, tenant_id: UUID) -> GuardrailSettings | None:
        async with tenant_session(self._sessions, tenant_id) as session:
            stored = await PgGuardrailRepository(session, tenant_id).get()
        return stored[0] if stored else None
