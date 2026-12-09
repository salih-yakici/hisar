"""Kurum koruma tabanı (göç 0115): kurum başına tek satır. RLS + açık tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.json_values import as_object
from modules.guard.ports import FloorRecord, JsonObject


def _record(r: Row[Any]) -> FloorRecord:
    value: object = r.rules
    return FloorRecord(as_object(json.loads(value) if isinstance(value, str) else value), r.updated_at, r.updated_by)


class PgFloorRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def get(self) -> FloorRecord | None:
        row = (await self._s.execute(text("SELECT rules, updated_at, updated_by FROM guard_floors "
                                          "WHERE tenant_id = :t"), {"t": self._t})).first()
        return _record(row) if row else None

    async def save(self, rules: JsonObject, actor: UUID | None) -> FloorRecord:
        return _record((await self._s.execute(text("""
            INSERT INTO guard_floors (tenant_id, rules, updated_by) VALUES (:t, CAST(:r AS jsonb), :by)
            ON CONFLICT (tenant_id) DO UPDATE
               SET rules = EXCLUDED.rules, updated_by = EXCLUDED.updated_by, updated_at = now()
             WHERE guard_floors.tenant_id = :t
            RETURNING rules, updated_at, updated_by"""),
            {"t": self._t, "r": json.dumps(rules, ensure_ascii=False), "by": actor})).one())
