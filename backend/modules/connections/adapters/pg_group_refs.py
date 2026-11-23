"""Bağlantı kayıtlarındaki grup yolları (YT3 K6, `hisar_core.resource_access.GroupReferences`): grup silinirken
platform aynı işlemde sayar ve temizler; tabloyu connections yazar (B1). MCP ve REST bağlantıları aynı tabloda; tek
kademe (kullanır). Yol ve alt yolları (`yol/…`) birlikte."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from hisar_core.group_refs_sql import ONLY_IN_TREE, drop, touches, tree_params
from hisar_core.resource_access import GrantedRecord, Grants


class PgConnectionGroupRefs:
    kind = "connection"

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def count(self, path: str) -> int:
        return (await self._s.execute(text(f"""
            SELECT count(*) FROM mcp_connections WHERE tenant_id = :t AND {touches()}"""),
                                      tree_params(self._t, path))).scalar_one()

    async def sole_use(self, path: str) -> int:
        return (await self._s.execute(text(f"""
            SELECT count(*) FROM mcp_connections WHERE tenant_id = :t AND {ONLY_IN_TREE}"""),
                                      tree_params(self._t, path))).scalar_one()

    async def remove(self, path: str) -> int:
        return await affected(self._s, text(f"""
            UPDATE mcp_connections SET {drop()} WHERE tenant_id = :t AND {touches()}"""),
                                     tree_params(self._t, path))

    async def granted(self, groups: tuple[str, ...]) -> list[GrantedRecord]:
        rows = await self._s.execute(text("""
            SELECT id::text AS id, name AS name, allowed_groups FROM mcp_connections
             WHERE tenant_id = :t AND allowed_groups && :g ORDER BY name"""), {"t": self._t, "g": list(groups)})
        return [GrantedRecord(self.kind, r.id, r.name, Grants(tuple(r.allowed_groups))) for r in rows]
