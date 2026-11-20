"""Asistan kayıtlarındaki grup yolları (YT3 K6, `hisar_core.resource_access.GroupReferences`): grup silinirken
platform aynı işlemde sayar ve temizler; tabloyu studio yazar (B1). Yol ve alt yolları (`yol/…`) birlikte."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_IN_TREE = "(g = :p OR starts_with(g, :pre))"
_ALL = "allowed_groups || view_groups || edit_groups || delete_groups"
_ANY = f"EXISTS (SELECT 1 FROM unnest({_ALL}) g WHERE {_IN_TREE})"


def _drop(column: str) -> str:
    return f"{column} = ARRAY(SELECT g FROM unnest({column}) g WHERE NOT {_IN_TREE})"


class PgAssistantGroupRefs:
    kind = "assistant"

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    def _params(self, path: str) -> dict:
        return {"t": self._t, "p": path, "pre": f"{path}/"}

    async def count(self, path: str) -> int:
        return (await self._s.execute(text(f"SELECT count(*) FROM assistants WHERE tenant_id = :t AND {_ANY}"),
                                      self._params(path))).scalar_one()

    async def sole_use(self, path: str) -> int:
        return (await self._s.execute(text(f"""
            SELECT count(*) FROM assistants
             WHERE tenant_id = :t AND cardinality(allowed_groups) > 0
               AND NOT EXISTS (SELECT 1 FROM unnest(allowed_groups) g WHERE NOT {_IN_TREE})"""),
                                      self._params(path))).scalar_one()

    async def remove(self, path: str) -> int:
        columns = ", ".join(_drop(c) for c in ("allowed_groups", "view_groups", "edit_groups", "delete_groups"))
        result = await self._s.execute(text(f"UPDATE assistants SET {columns} WHERE tenant_id = :t AND {_ANY}"),
                                       self._params(path))
        return result.rowcount
