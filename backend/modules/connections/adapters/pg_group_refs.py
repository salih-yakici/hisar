"""Bağlantı kayıtlarındaki grup yolları (YT3 K6, `hisar_core.resource_access.GroupReferences`): grup silinirken
platform aynı işlemde sayar ve temizler; tabloyu connections yazar (B1). MCP ve REST bağlantıları aynı tabloda; tek
kademe (kullanır). Yol ve alt yolları (`yol/…`) birlikte."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_IN_TREE = "(g = :p OR starts_with(g, :pre))"
_ANY = f"EXISTS (SELECT 1 FROM unnest(allowed_groups) g WHERE {_IN_TREE})"


class PgConnectionGroupRefs:
    kind = "connection"

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    def _params(self, path: str) -> dict:
        return {"t": self._t, "p": path, "pre": f"{path}/"}

    async def count(self, path: str) -> int:
        return (await self._s.execute(text(f"SELECT count(*) FROM mcp_connections WHERE tenant_id = :t AND {_ANY}"),
                                      self._params(path))).scalar_one()

    async def sole_use(self, path: str) -> int:
        return (await self._s.execute(text(f"""
            SELECT count(*) FROM mcp_connections
             WHERE tenant_id = :t AND cardinality(allowed_groups) > 0
               AND NOT EXISTS (SELECT 1 FROM unnest(allowed_groups) g WHERE NOT {_IN_TREE})"""),
                                      self._params(path))).scalar_one()

    async def remove(self, path: str) -> int:
        result = await self._s.execute(text(f"""
            UPDATE mcp_connections
               SET allowed_groups = ARRAY(SELECT g FROM unnest(allowed_groups) g WHERE NOT {_IN_TREE})
             WHERE tenant_id = :t AND {_ANY}"""), self._params(path))
        return result.rowcount
