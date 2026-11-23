"""`VoiceTablesFor`'un uygulaması: çağıranın açık transaction'ında ses kütüphanesinin kullanır grupları (YT3 K6, K9) —
studio bağımlılık uyarısı (`VoiceAccess`) ve grup silmede sayım / temizlik (`GroupReferences`; tabloyu voice yazar,
B1). Tek kademe (kullanır); yol ve alt yolları birlikte."""
from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.group_refs_sql import ONLY_IN_TREE, drop, touches, tree_params
from hisar_core.resource_access import GrantedRecord, Grants


class PgVoiceGroupRefs:
    kind = "voice"

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def count(self, path: str) -> int:
        return (await self._s.execute(text(f"SELECT count(*) FROM voice_profiles WHERE tenant_id = :t AND {touches()}"),
                                      tree_params(self._t, path))).scalar_one()

    async def sole_use(self, path: str) -> int:
        return (await self._s.execute(text(f"""
            SELECT count(*) FROM voice_profiles WHERE tenant_id = :t AND {ONLY_IN_TREE}"""),
                                      tree_params(self._t, path))).scalar_one()

    async def remove(self, path: str) -> int:
        result = await self._s.execute(text(f"UPDATE voice_profiles SET {drop()} WHERE tenant_id = :t AND {touches()}"),
                                       tree_params(self._t, path))
        return result.rowcount

    async def granted(self, groups: tuple[str, ...]) -> list[GrantedRecord]:
        rows = await self._s.execute(text("""
            SELECT id::text AS id, name AS name, allowed_groups FROM voice_profiles
             WHERE tenant_id = :t AND allowed_groups && :g ORDER BY name"""), {"t": self._t, "g": list(groups)})
        return [GrantedRecord(self.kind, r.id, r.name, Grants(tuple(r.allowed_groups))) for r in rows]


class PgVoiceAccess:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def groups(self) -> Mapping[str, tuple[str, ...]]:
        rows = await self._s.execute(text("""
            SELECT id, allowed_groups FROM voice_profiles
             WHERE tenant_id = :t AND cardinality(allowed_groups) > 0 AND status <> 'revoked'"""), {"t": self._t})
        return {str(r.id): tuple(r.allowed_groups) for r in rows}


class PgVoiceTables:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self.access = PgVoiceAccess(session, tenant_id)
        self.group_refs = PgVoiceGroupRefs(session, tenant_id)
