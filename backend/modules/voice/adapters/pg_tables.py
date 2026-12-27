"""`VoiceTablesFor`'un uygulaması: çağıranın açık transaction'ında ses kütüphanesinin kullanır grupları (YT3 K6, K9) —
studio bağımlılık uyarısı ve görüşme sesi soruları (`VoiceAccess`, GSS) ile grup silmede sayım / temizlik
(`GroupReferences`; tabloyu voice yazar, B1). Tek kademe (kullanır); yol ve alt yolları birlikte."""
from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from hisar_core.group_refs_sql import ONLY_IN_TREE, drop, touches, tree_params
from hisar_core.resource_access import GrantedRecord, Grants
from modules.voice.contract import VoiceUnfitReason
from modules.voice.domain.voices import PresetVoices, call_voice, clone_id, general_unfit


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
        return await affected(self._s, text(f"UPDATE voice_profiles SET {drop()} WHERE tenant_id = :t AND {touches()}"),
                              tree_params(self._t, path))

    async def granted(self, groups: tuple[str, ...]) -> list[GrantedRecord]:
        rows = await self._s.execute(text("""
            SELECT id::text AS id, name AS name, allowed_groups FROM voice_profiles
             WHERE tenant_id = :t AND allowed_groups && :g ORDER BY name"""), {"t": self._t, "g": list(groups)})
        return [GrantedRecord(self.kind, r.id, r.name, Grants(tuple(r.allowed_groups))) for r in rows]


class PgVoiceAccess:
    """`presets`: hazır ses bilgisi (GSS Y9; bileşim açılışta bağlar). Bağlanmamışsa görüşme sesi soruları hata
    verir."""

    def __init__(self, session: AsyncSession, tenant_id: UUID, presets: PresetVoices | None = None) -> None:
        self._s, self._t, self._presets = session, tenant_id, presets

    async def groups(self) -> Mapping[str, tuple[str, ...]]:
        rows = await self._s.execute(text("""
            SELECT id, allowed_groups FROM voice_profiles
             WHERE tenant_id = :t AND cardinality(allowed_groups) > 0 AND status <> 'revoked'"""), {"t": self._t})
        return {str(r.id): tuple(r.allowed_groups) for r in rows}

    async def call_voice(self, voice_id: str) -> str:
        return call_voice(self._bound(), voice_id)

    async def unfit_for_general(self, voice_id: str) -> VoiceUnfitReason | None:
        presets, cid, row = self._bound(), clone_id(voice_id), None
        if cid is not None:
            row = (await self._s.execute(text("""
                SELECT status, allowed_groups FROM voice_profiles WHERE tenant_id = :t AND id = :v"""),
                                         {"t": self._t, "v": cid})).first()
        return general_unfit(presets, voice_id, None if row is None else (row.status, tuple(row.allowed_groups)))

    def _bound(self) -> PresetVoices:
        if self._presets is None:
            raise RuntimeError("hazır ses bilgisi bağlanmadı (PgVoiceTables presets)")
        return self._presets


class PgVoiceTables:
    """Bileşim `partial(PgVoiceTables, presets=...)` ile bağlar (`VoiceTablesFor` imzası aynı kalır)."""

    def __init__(self, session: AsyncSession, tenant_id: UUID, presets: PresetVoices | None = None) -> None:
        self.access = PgVoiceAccess(session, tenant_id, presets)
        self.group_refs = PgVoiceGroupRefs(session, tenant_id)
