"""Genel asistan ayarı (göç 0028, 0122, 0123; ADR-037 GY eki): RLS + açık tenant_id (ANAYASA §7.1). Satır yoksa
varsayılan. Genel sohbete bağlı koleksiyonlar `general_assistant_collections`'ta: FK'sız (ADR-060), temizlik olayla
(`studio.on_collection_deleted`). Anahtar sütunlarının adları `GeneralSwitch`'ten (sabit küme, kullanıcı girdisi
değil)."""
from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.studio.contract import GeneralAssistantSettings, GeneralSwitch

_COLUMNS = ", ".join(GeneralSwitch)
_GET = text(f"""SELECT enabled, instructions, changed_by, changed_at, {_COLUMNS}
                  FROM tenant_general_assistant WHERE tenant_id = :t""")
_LINKED = text("SELECT collection_id FROM general_assistant_collections WHERE tenant_id = :t ORDER BY collection_id")
_UNLINK_ALL = text("DELETE FROM general_assistant_collections WHERE tenant_id = :t")
_LINK = text("INSERT INTO general_assistant_collections (tenant_id, collection_id) "
             "SELECT :t, unnest(CAST(:ids AS uuid[]))")


class PgGeneralAssistantRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def get(self) -> GeneralAssistantSettings:
        row = (await self._s.execute(_GET, {"t": self._t})).first()
        if row is None:
            return GeneralAssistantSettings()
        return GeneralAssistantSettings(bool(row.enabled), row.instructions or "", row.changed_by, row.changed_at,
                                        **{s.value: bool(getattr(row, s.value)) for s in GeneralSwitch})

    async def save(self, *, enabled: bool, instructions: str, actor: str,
                   switches: Mapping[GeneralSwitch, bool] | None = None) -> None:
        chosen = {GeneralSwitch(k): bool(v) for k, v in (switches or {}).items()}     # bilinmeyen ad: ValueError
        names = "".join(f", {s.value}" for s in chosen)
        values = "".join(f", :{s.value}" for s in chosen)
        updates = "".join(f", {s.value} = EXCLUDED.{s.value}" for s in chosen)
        await self._s.execute(text(f"""
            INSERT INTO tenant_general_assistant (tenant_id, enabled, instructions, changed_by, changed_at{names})
            VALUES (:t, :e, :i, :by, now(){values})
            ON CONFLICT (tenant_id) DO UPDATE SET enabled = EXCLUDED.enabled, instructions = EXCLUDED.instructions,
              changed_by = EXCLUDED.changed_by, changed_at = now(){updates}"""),
            {"t": self._t, "e": enabled, "i": instructions, "by": actor, **{s.value: v for s, v in chosen.items()}})

    async def collection_ids(self) -> tuple[UUID, ...]:
        return tuple(r[0] for r in await self._s.execute(_LINKED, {"t": self._t}))

    async def set_collections(self, collection_ids: tuple[UUID, ...]) -> None:
        await self._s.execute(_UNLINK_ALL, {"t": self._t})
        if collection_ids:
            await self._s.execute(_LINK, {"t": self._t, "ids": list(collection_ids)})
