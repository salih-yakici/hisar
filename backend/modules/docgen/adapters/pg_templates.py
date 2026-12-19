"""Kurum sunum şablonları (göç 0121): RLS + her sorguda açık tenant_id (ANAYASA §7.1). Kurum başına tek varsayılan
(kısmi tekil dizin); anahtar, özet ve envanter yalnızca eklemede yazılır (uygulama rolünün UPDATE yetkisi o sütunlarda
yok)."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.json_values import as_object
from modules.docgen.ports import JsonObject, NewTemplate, TemplateRecord

_COLS = ("id, name, is_default, object_key, logo_key, inventory, size, sha256, created_by, created_at, "
         "updated_at")


def _record(r: Row[Any]) -> TemplateRecord:
    return TemplateRecord(id=r.id, name=r.name, is_default=r.is_default, object_key=r.object_key,
                          logo_key=r.logo_key, inventory=_json(r.inventory), size=r.size, sha256=r.sha256,
                          created_by=r.created_by, created_at=r.created_at, updated_at=r.updated_at)


def _json(value: object) -> JsonObject:
    return as_object(json.loads(value) if isinstance(value, str) else value)


class PgTemplateRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def _one(self, sql: str, params: dict[str, object]) -> TemplateRecord | None:
        row = (await self._s.execute(text(sql), {"t": self._t, **params})).first()
        return _record(row) if row else None

    async def list(self) -> list[TemplateRecord]:
        rows = await self._s.execute(text(f"SELECT {_COLS} FROM presentation_templates WHERE tenant_id = :t "
                                          "ORDER BY is_default DESC, lower(name), created_at"), {"t": self._t})
        return [_record(r) for r in rows]

    async def get(self, template_id: UUID) -> TemplateRecord | None:
        return await self._one(f"SELECT {_COLS} FROM presentation_templates WHERE tenant_id = :t AND id = :id",
                               {"id": template_id})

    async def get_default(self) -> TemplateRecord | None:
        return await self._one(f"SELECT {_COLS} FROM presentation_templates WHERE tenant_id = :t AND is_default", {})

    async def count(self) -> int:
        return (await self._s.execute(text("SELECT count(*) FROM presentation_templates WHERE tenant_id = :t"),
                                      {"t": self._t})).scalar_one()

    async def _drop_default(self, keep: UUID | None) -> None:
        # Ayrı komut: kısmi tekil dizin satır satır denetlenir, eski varsayılan önce düşer
        await self._s.execute(text("UPDATE presentation_templates SET is_default = false, updated_at = now() "
                                   "WHERE tenant_id = :t AND is_default AND id IS DISTINCT FROM :k"),
                              {"t": self._t, "k": keep})

    async def create(self, template: NewTemplate) -> TemplateRecord:
        if template.is_default:
            await self._drop_default(template.id)
        row = (await self._s.execute(text(f"""
            INSERT INTO presentation_templates (tenant_id, id, name, is_default, object_key, inventory, size, sha256,
                                                created_by)
            VALUES (:t, :id, :n, :d, :k, CAST(:inv AS jsonb), :size, :sha, :by) RETURNING {_COLS}"""),
            {"t": self._t, "id": template.id, "n": template.name, "d": template.is_default, "k": template.object_key,
             "inv": json.dumps(template.inventory, ensure_ascii=False), "size": template.size,
             "sha": template.sha256, "by": template.created_by})).one()
        return _record(row)

    async def rename(self, template_id: UUID, name: str) -> TemplateRecord | None:
        return await self._one(f"UPDATE presentation_templates SET name = :n, updated_at = now() "
                               f"WHERE tenant_id = :t AND id = :id RETURNING {_COLS}", {"id": template_id, "n": name})

    async def set_default(self, template_id: UUID | None) -> bool:
        if template_id is not None and await self.get(template_id) is None:
            return False
        await self._drop_default(template_id)
        if template_id is not None:
            await self._s.execute(text("UPDATE presentation_templates SET is_default = true, updated_at = now() "
                                       "WHERE tenant_id = :t AND id = :id AND NOT is_default"),
                                  {"t": self._t, "id": template_id})
        return True

    async def set_logo(self, template_id: UUID, logo_key: str | None) -> TemplateRecord | None:
        return await self._one(f"UPDATE presentation_templates SET logo_key = :k, updated_at = now() "
                               f"WHERE tenant_id = :t AND id = :id RETURNING {_COLS}",
                               {"id": template_id, "k": logo_key})

    async def delete(self, template_id: UUID) -> bool:
        result = await self._s.execute(text("DELETE FROM presentation_templates WHERE tenant_id = :t AND id = :id "
                                            "RETURNING id"), {"t": self._t, "id": template_id})
        return result.first() is not None
