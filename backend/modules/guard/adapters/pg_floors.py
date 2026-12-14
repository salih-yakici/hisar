"""Kurum koruma tabanı (göç 0115) ve kurum anahtarı `protection_off` (göç 0116): kurum başına tek satır. RLS + açık
tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.json_values import as_object
from modules.guard.ports import FloorRecord, JsonObject

_COLUMNS = "rules, updated_at, updated_by, protection_off"


def _record(r: Row[Any]) -> FloorRecord:
    value: object = r.rules
    return FloorRecord(as_object(json.loads(value) if isinstance(value, str) else value), r.updated_at, r.updated_by,
                       r.protection_off)


class PgFloorRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def get(self) -> FloorRecord | None:
        row = (await self._s.execute(text(f"SELECT {_COLUMNS} FROM guard_floors WHERE tenant_id = :t"),
                                     {"t": self._t})).first()
        return _record(row) if row else None

    async def save(self, rules: JsonObject, actor: UUID | None) -> FloorRecord:
        return _record((await self._s.execute(text(f"""
            INSERT INTO guard_floors (tenant_id, rules, updated_by) VALUES (:t, CAST(:r AS jsonb), :by)
            ON CONFLICT (tenant_id) DO UPDATE
               SET rules = EXCLUDED.rules, updated_by = EXCLUDED.updated_by, updated_at = now()
             WHERE guard_floors.tenant_id = :t
            RETURNING {_COLUMNS}"""),
            {"t": self._t, "r": json.dumps(rules, ensure_ascii=False), "by": actor})).one())

    async def set_protection(self, *, off: bool, empty_rules: JsonObject, actor: UUID | None) -> bool:
        """Kuralların `updated_at` / `updated_by`'ı değişmez (kim, ne zaman denetim kaydında)."""
        row = (await self._s.execute(text("""
            INSERT INTO guard_floors (tenant_id, rules, protection_off, updated_by)
            VALUES (:t, CAST(:r AS jsonb), :off, :by)
            ON CONFLICT (tenant_id) DO UPDATE SET protection_off = EXCLUDED.protection_off
             WHERE guard_floors.tenant_id = :t AND guard_floors.protection_off IS DISTINCT FROM EXCLUDED.protection_off
            RETURNING tenant_id"""),
            {"t": self._t, "r": json.dumps(empty_rules, ensure_ascii=False), "off": off, "by": actor})).first()
        return row is not None
