from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.studio.contract import EmbedSettings


class PgEmbedRepository:
    """Asistan başına gömme ayarı (göç 0013): bileşik FK + RLS + açık tenant_id (ANAYASA §7.1)."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def get(self, assistant_id: UUID) -> EmbedSettings:
        row = (await self._s.execute(text(
            "SELECT enabled, allowed_origins, write_enabled, environment FROM assistant_embeds"
            " WHERE tenant_id = :t AND assistant_id = :a"),
            {"t": self._t, "a": assistant_id})).first()
        return EmbedSettings(row.enabled, tuple(row.allowed_origins), row.write_enabled, row.environment) \
            if row else EmbedSettings()

    async def save(self, assistant_id: UUID, settings: EmbedSettings) -> None:
        await self._s.execute(text("""
            INSERT INTO assistant_embeds (tenant_id, assistant_id, enabled, allowed_origins, write_enabled,
                                          environment)
            VALUES (:t, :a, :e, :o, :w, :env)
            ON CONFLICT (tenant_id, assistant_id) DO UPDATE
               SET enabled = EXCLUDED.enabled, allowed_origins = EXCLUDED.allowed_origins,
                   write_enabled = EXCLUDED.write_enabled, environment = EXCLUDED.environment, updated_at = now()
             WHERE assistant_embeds.tenant_id = :t"""),
            {"t": self._t, "a": assistant_id, "e": settings.enabled, "o": list(settings.origins),
             "w": settings.write_enabled, "env": settings.environment})
