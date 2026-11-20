"""Koleksiyon kayıtlarındaki grup yolları (YT3 K6, `hisar_core.resource_access.GroupReferences`): grup silinirken
platform aynı işlemde sayar ve temizler; tabloyu knowledge yazar (B1). Yol ve alt yolları (`yol/…`) birlikte.
Temizlenen koleksiyonun parça kopyası (`chunks.acl_groups`, arama süzgeci) aynı işlemde koleksiyondan yenilenir."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.resource_access import Grants, use_groups
from modules.knowledge.adapters.pg_vector_index import PgVectorIndex

_IN_TREE = "(g = :p OR starts_with(g, :pre))"
_ALL = "allowed_groups || view_groups || edit_groups || delete_groups"
_ANY = f"EXISTS (SELECT 1 FROM unnest({_ALL}) g WHERE {_IN_TREE})"


def _drop(column: str) -> str:
    return f"{column} = ARRAY(SELECT g FROM unnest({column}) g WHERE NOT {_IN_TREE})"


class PgCollectionGroupRefs:
    kind = "collection"

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    def _params(self, path: str) -> dict:
        return {"t": self._t, "p": path, "pre": f"{path}/"}

    async def count(self, path: str) -> int:
        return (await self._s.execute(text(f"SELECT count(*) FROM collections WHERE tenant_id = :t AND {_ANY}"),
                                      self._params(path))).scalar_one()

    async def sole_use(self, path: str) -> int:
        return (await self._s.execute(text(f"""
            SELECT count(*) FROM collections
             WHERE tenant_id = :t AND cardinality(allowed_groups) > 0
               AND NOT EXISTS (SELECT 1 FROM unnest(allowed_groups) g WHERE NOT {_IN_TREE})"""),
                                      self._params(path))).scalar_one()

    async def remove(self, path: str) -> int:
        columns = ", ".join(_drop(c) for c in ("allowed_groups", "view_groups", "edit_groups", "delete_groups"))
        changed = (await self._s.execute(text(f"""
            UPDATE collections SET {columns}, updated_at = now() WHERE tenant_id = :t AND {_ANY}
            RETURNING id, allowed_groups, view_groups, edit_groups, delete_groups"""), self._params(path))).all()
        index = PgVectorIndex(self._s, self._t)       # parça süzgeci koleksiyon güncellemesindeki gibi port üzerinden
        for row in changed:
            await index.set_acl(row.id, use_groups(Grants(tuple(row.allowed_groups), tuple(row.view_groups),
                                                          tuple(row.edit_groups), tuple(row.delete_groups))))
        return len(changed)
