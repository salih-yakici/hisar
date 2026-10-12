"""Kurum talimatı (göç 0034): RLS + açık tenant_id (ANAYASA §7.1). Satır yoksa boş."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from portal_api.domain.agent_settings import AgentSettings


class PgAgentSettingsRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def get(self) -> AgentSettings:
        row = (await self._s.execute(text(
            "SELECT instructions, changed_by, changed_at FROM tenant_agent_settings WHERE tenant_id = :t"),
            {"t": self._t})).first()
        return AgentSettings(row.instructions or "", row.changed_by, row.changed_at) if row else AgentSettings()

    async def save(self, instructions: str, actor: str) -> None:
        await self._s.execute(text("""
            INSERT INTO tenant_agent_settings (tenant_id, instructions, changed_by, changed_at)
            VALUES (:t, :i, :by, now())
            ON CONFLICT (tenant_id) DO UPDATE SET instructions = EXCLUDED.instructions,
              changed_by = EXCLUDED.changed_by, changed_at = now()"""),
            {"t": self._t, "i": instructions, "by": actor})
