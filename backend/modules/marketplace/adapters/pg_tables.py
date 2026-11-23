"""`MarketplaceTablesFor`'un uygulaması: çağıranın açık transaction'ında pazaryeri tabloları (portalın kiracı işlemi).
Kurulumlardaki grup yolları (YT3 K6, `GroupReferences`): grup silinirken platform aynı işlemde sayar ve temizler;
tabloyu marketplace yazar (B1). Tek kademe (kullanır); yol ve alt yolları birlikte."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.group_refs_sql import ONLY_IN_TREE, drop, touches, tree_params
from hisar_core.resource_access import GrantedRecord, Grants


class PgInstallationGroupRefs:
    kind = "installation"

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def count(self, path: str) -> int:
        return (await self._s.execute(text(f"SELECT count(*) FROM installations WHERE tenant_id = :t AND {touches()}"),
                                      tree_params(self._t, path))).scalar_one()

    async def sole_use(self, path: str) -> int:
        return (await self._s.execute(text(f"""
            SELECT count(*) FROM installations WHERE tenant_id = :t AND {ONLY_IN_TREE}"""),
                                      tree_params(self._t, path))).scalar_one()

    async def remove(self, path: str) -> int:
        result = await self._s.execute(text(f"UPDATE installations SET {drop()} WHERE tenant_id = :t AND {touches()}"),
                                       tree_params(self._t, path))
        return result.rowcount

    async def granted(self, groups: tuple[str, ...]) -> list[GrantedRecord]:
        rows = await self._s.execute(text("""
            SELECT slug AS id, slug AS name, allowed_groups FROM installations
             WHERE tenant_id = :t AND allowed_groups && :g ORDER BY slug"""), {"t": self._t, "g": list(groups)})
        return [GrantedRecord(self.kind, r.id, r.name, Grants(tuple(r.allowed_groups))) for r in rows]


class PgMarketplaceTables:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self.group_refs = PgInstallationGroupRefs(session, tenant_id)
