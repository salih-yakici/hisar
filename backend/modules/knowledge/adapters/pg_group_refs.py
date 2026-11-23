"""Koleksiyon kayıtlarındaki grup yolları (YT3 K6, `hisar_core.resource_access.GroupReferences`): grup silinirken
platform aynı işlemde sayar ve temizler; tabloyu knowledge yazar (B1). Yol ve alt yolları (`yol/…`) birlikte.
Temizlenen koleksiyonun parça kopyası (`chunks.acl_groups`, arama süzgeci) aynı işlemde koleksiyondan yenilenir."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.group_refs_sql import ALL_GROUP_COLUMNS, GRANT_COLUMNS, ONLY_IN_TREE, drop, touches, tree_params
from hisar_core.resource_access import GrantedRecord, Grants, use_groups
from modules.knowledge.adapters.pg_vector_index import PgVectorIndex

_ANY = touches(ALL_GROUP_COLUMNS)


class PgCollectionGroupRefs:
    kind = "collection"

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def count(self, path: str) -> int:
        return (await self._s.execute(text(f"SELECT count(*) FROM collections WHERE tenant_id = :t AND {_ANY}"),
                                      tree_params(self._t, path))).scalar_one()

    async def sole_use(self, path: str) -> int:
        return (await self._s.execute(text(f"SELECT count(*) FROM collections WHERE tenant_id = :t AND {ONLY_IN_TREE}"),
                                      tree_params(self._t, path))).scalar_one()

    async def remove(self, path: str) -> int:
        changed = (await self._s.execute(text(f"""
            UPDATE collections SET {drop(GRANT_COLUMNS)}, updated_at = now() WHERE tenant_id = :t AND {_ANY}
            RETURNING id, allowed_groups, view_groups, edit_groups, delete_groups"""),
            tree_params(self._t, path))).all()
        index = PgVectorIndex(self._s, self._t)       # parça süzgeci koleksiyon güncellemesindeki gibi port üzerinden
        for row in changed:
            await index.set_acl(row.id, use_groups(Grants(tuple(row.allowed_groups), tuple(row.view_groups),
                                                          tuple(row.edit_groups), tuple(row.delete_groups))))
        return len(changed)

    async def granted(self, groups: tuple[str, ...]) -> list[GrantedRecord]:
        rows = await self._s.execute(text(f"""
            SELECT id::text AS id, name AS name, allowed_groups, view_groups, edit_groups, delete_groups
              FROM collections
             WHERE tenant_id = :t AND ({ALL_GROUP_COLUMNS}) && :g
             ORDER BY name"""), {"t": self._t, "g": list(groups)})
        return [GrantedRecord(self.kind, r.id, r.name, Grants(tuple(r.allowed_groups), tuple(r.view_groups),
                                                              tuple(r.edit_groups), tuple(r.delete_groups)))
                for r in rows]
