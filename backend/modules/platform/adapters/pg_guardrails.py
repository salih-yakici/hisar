from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.json_values import is_object
from modules.platform.contract import GuardrailSettings


class PgGuardrailRepository:
    """Kiracı başına tek satır (göç 0012). RLS + açık tenant_id (ANAYASA §7.1)."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def get(self) -> tuple[GuardrailSettings, datetime | None] | None:
        row = (await self._s.execute(text(
            "SELECT settings, applied_at FROM tenant_guardrails WHERE tenant_id = :t"), {"t": self._t})).first()
        if row is None:
            return None
        raw: dict[str, Any] = row.settings if is_object(row.settings) else json.loads(row.settings)
        return GuardrailSettings.from_dict(raw), row.applied_at

    async def save(self, settings: GuardrailSettings, pack_version: int, updated_by: UUID | None) -> datetime:
        return (await self._s.execute(text("""
            INSERT INTO tenant_guardrails (tenant_id, settings, pack_version, applied_at, updated_by)
            VALUES (:t, CAST(:s AS jsonb), :v, now(), :by)
            ON CONFLICT (tenant_id) DO UPDATE
               SET settings = EXCLUDED.settings, pack_version = EXCLUDED.pack_version,
                   applied_at = now(), updated_by = EXCLUDED.updated_by, updated_at = now()
             WHERE tenant_guardrails.tenant_id = :t
            RETURNING applied_at"""),
            {"t": self._t, "s": json.dumps(settings.to_dict(), ensure_ascii=False), "v": pack_version,
             "by": updated_by})).scalar_one()
