"""Genel asistan ayarı (göç 0028, ADR-037): RLS + açık tenant_id (ANAYASA §7.1). Satır yoksa varsayılan."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.studio.contract import GeneralAssistantSettings


class PgGeneralAssistantRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def get(self) -> GeneralAssistantSettings:
        row = (await self._s.execute(text(
            "SELECT enabled, instructions, changed_by, changed_at FROM tenant_general_assistant WHERE tenant_id = :t"),
            {"t": self._t})).first()
        if row is None:
            return GeneralAssistantSettings()
        return GeneralAssistantSettings(bool(row.enabled), row.instructions or "", row.changed_by, row.changed_at)

    async def save(self, enabled: bool, instructions: str, actor: str) -> None:  # noqa: FBT001 DZ2 taban (ADR-094)
        await self._s.execute(text("""
            INSERT INTO tenant_general_assistant (tenant_id, enabled, instructions, changed_by, changed_at)
            VALUES (:t, :e, :i, :by, now())
            ON CONFLICT (tenant_id) DO UPDATE SET enabled = EXCLUDED.enabled, instructions = EXCLUDED.instructions,
              changed_by = EXCLUDED.changed_by, changed_at = now()"""),
            {"t": self._t, "e": enabled, "i": instructions, "by": actor})
