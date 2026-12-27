"""Proje paylaşımlarındaki grup yolları (PPY; `GroupReferences`, YT3 K6): grup silinince paylaşım satırı aynı işlemde
gider, aynı adla açılan grup yetkiyi devralmaz. Proje kurum kaynağı değildir (ANAYASA §7.18 › Kişisel kayıt):
`RESOURCES` defterinde yoktur ve yöneticinin Kaynaklar ekranına adı düşmez (`granted` boş; security şart 2.13)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from hisar_core.group_refs_sql import touches, tree_params
from hisar_core.resource_access import GrantedRecord

_IN_SHARE = touches("ARRAY[group_path]")
_PROJECTS = f"SELECT project_id FROM project_shares WHERE tenant_id = :t AND {_IN_SHARE}"


class PgProjectGroupRefs:
    kind = "project"

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def count(self, path: str) -> int:
        return (await self._s.execute(text(
            f"SELECT count(DISTINCT project_id) FROM project_shares WHERE tenant_id = :t AND {_IN_SHARE}"),
            tree_params(self._t, path))).scalar_one()

    async def sole_use(self, path: str) -> int:
        """Boş paylaşım listesi kimseye açık demektir: silme erişimi hiçbir zaman genişletmez."""
        return 0

    async def remove(self, path: str) -> int:
        """Paylaşım değişikliği gibi projenin sürümünü artırır; önce proje satırı (paylaşım yazmayla aynı kilit
        sırası)."""
        params = tree_params(self._t, path)
        changed = await affected(self._s, text(
            f"UPDATE projects SET version = version + 1 WHERE tenant_id = :t AND id IN ({_PROJECTS})"), params)
        await self._s.execute(text(f"DELETE FROM project_shares WHERE tenant_id = :t AND {_IN_SHARE}"), params)
        return changed

    async def granted(self, groups: tuple[str, ...]) -> list[GrantedRecord]:
        return []
