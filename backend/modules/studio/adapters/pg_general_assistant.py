"""Genel asistan ayarı (göç 0028, 0122–0125, 0127, 0129, 0138; ADR-037 GY eki, RE, GSA, GSS, IKK): RLS + açık tenant_id
(ANAYASA §7.1). Satır yoksa varsayılan. Genel sohbete bağlı koleksiyonlar `general_assistant_collections`'ta: FK'sız
(ADR-060), temizlik olayla (`studio.on_collection_deleted`). Anahtar sütunlarının adları `GeneralSwitch`'ten (sabit
küme, kullanıcı girdisi değil)."""
from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from modules.inference.contract import ReasoningEffort
from modules.studio.contract import (
    GeneralAssistantSettings,
    GeneralIdentityField,
    GeneralSetupState,
    GeneralSwitch,
)
from modules.studio.contract.reasoning import stored_reasoning

_COLUMNS = ", ".join(GeneralSwitch)
_GET = text(f"""SELECT enabled, instructions, changed_by, changed_at, reasoning_effort, voice, name, avatar,
                       setup_state, {_COLUMNS}
                  FROM tenant_general_assistant WHERE tenant_id = :t""")
_COMPLETE_SETUP = text("""
    INSERT INTO tenant_general_assistant AS g (tenant_id, instructions, name, avatar, setup_state, changed_by,
                                               changed_at)
    VALUES (:t, :i, :name, :avatar, 'done', :by, now())
    ON CONFLICT (tenant_id) DO UPDATE SET instructions = EXCLUDED.instructions, name = EXCLUDED.name,
      avatar = COALESCE(EXCLUDED.avatar, g.avatar), setup_state = 'done', changed_by = EXCLUDED.changed_by,
      changed_at = now()
    WHERE g.setup_state <> 'done'""")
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
                                        **{s.value: bool(getattr(row, s.value)) for s in GeneralSwitch},
                                        reasoning_effort=stored_reasoning(row.reasoning_effort), voice=row.voice,
                                        name=row.name, avatar=row.avatar,
                                        setup_state=GeneralSetupState(row.setup_state))

    async def save(self, *, enabled: bool, instructions: str | None, actor: str,
                   switches: Mapping[GeneralSwitch, bool] | None = None,
                   reasoning_effort: ReasoningEffort | None = None, reasoning_set: bool = False,
                   voice: str | None = None, voice_set: bool = False,
                   identity: Mapping[GeneralIdentityField, str | None] | None = None) -> None:
        chosen: dict[str, object] = {GeneralSwitch(k).value: bool(v) for k, v in (switches or {}).items()}
        if reasoning_set:                                       # yalnızca verildiyse yazılır (boş = gönderilmez)
            chosen["reasoning_effort"] = str(reasoning_effort) if reasoning_effort is not None else None
        if voice_set:                                           # yalnızca verildiyse yazılır (boş = görüşme sesi)
            chosen["voice"] = voice
        chosen.update((field, value) for field, value in (identity or {}).items())
        if instructions is not None:                            # None: değişmez
            chosen["instructions"] = instructions
        # Adlar sabit kümeden (GeneralSwitch, reasoning, voice, ad / simge, talimat). Yeni satırda verilmeyen talimat
        # varsayılan metindir: satırsız kurumun gördüğü değer değişmesin
        inserted = {"instructions": GeneralAssistantSettings().instructions, **chosen}
        updates = "".join(f", {name} = EXCLUDED.{name}" for name in chosen)
        changed = " OR ".join(f"g.{name} IS DISTINCT FROM EXCLUDED.{name}"
                              for name in ("instructions", "name") if name in chosen) or "false"
        await self._s.execute(text(f"""
            INSERT INTO tenant_general_assistant AS g (tenant_id, enabled, changed_by, changed_at,
                                                       {", ".join(inserted)})
            VALUES (:t, :e, :by, now(), {", ".join(f":{name}" for name in inserted)})
            ON CONFLICT (tenant_id) DO UPDATE SET enabled = EXCLUDED.enabled,
              setup_state = CASE WHEN g.setup_state = 'reminder' AND ({changed}) THEN 'done' ELSE g.setup_state END,
              changed_by = EXCLUDED.changed_by, changed_at = now(){updates}"""),
            {"t": self._t, "e": enabled, "by": actor, **inserted})

    async def complete_setup(self, *, name: str, instructions: str, avatar: str | None, actor: str) -> bool:
        return await affected(self._s, _COMPLETE_SETUP, {"t": self._t, "i": instructions, "name": name,
                                                         "avatar": avatar, "by": actor}) == 1

    async def collection_ids(self) -> tuple[UUID, ...]:
        return tuple(r[0] for r in await self._s.execute(_LINKED, {"t": self._t}))

    async def set_collections(self, collection_ids: tuple[UUID, ...]) -> None:
        await self._s.execute(_UNLINK_ALL, {"t": self._t})
        if collection_ids:
            await self._s.execute(_LINK, {"t": self._t, "ids": list(collection_ids)})
