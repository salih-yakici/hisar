"""Belleğim ve asistan belleği (AM5, ADR-084): kullanıcı kendi notlarını görür, düzeltir, siler, kapatır; asistan
belleğini yönetici yönetir. Denetim kaydı içeriksiz (yalnızca kapsam)."""
from __future__ import annotations

from datetime import datetime

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.harness.ports import MemoryScope
from modules.harness.services.long_memory import SETTINGS_KEY, assistant_namespace, settings_namespace, user_prefix

LIST_MAX = 500


def _prefix(namespace: tuple[str, ...]) -> str:
    return ".".join(namespace)


class MemoryService:
    def __init__(self, scope: MemoryScope) -> None:
        self._scope = scope

    def _mine(self, actor: Principal) -> str:
        return _prefix(user_prefix(actor.tenant_id, actor.subject))

    def _my_note(self, actor: Principal, note_id: str) -> tuple[str, str]:
        """Belleğim'de notun kimliği `<asistan özeti>.<anahtar>`: aynı not iki asistanda ayrı kayıttır."""
        scope, _, key = note_id.partition(".")
        if not key:
            raise AppError("not_found", 404, "Not bulunamadı")
        return f"{self._mine(actor)}.{scope}", key

    def _shared(self, actor: Principal, slug: str) -> str:
        if not actor.can(Perm.MEMORY_SHARED):
            raise AppError("not_found", 404, "Bulunamadı")    # üyeye varlığı sızmaz
        return _prefix(assistant_namespace(actor.tenant_id, slug))

    async def _list(self, actor: Principal, prefix: str) -> list[tuple[str, str, datetime]]:
        async with self._scope(actor.tenant_id) as uow:
            return await uow.memory.notes(prefix, LIST_MAX)

    async def _edit(self, actor: Principal, prefix: str, key: str, note: str, action: str) -> None:
        async with self._scope(actor.tenant_id) as uow:
            clean = " ".join(note.split())[:await uow.limits.get(actor.tenant_id, Limit.MEMORY_NOTE_CHARS)]
            if not clean:
                raise AppError("validation_error", 422, "Not boş olamaz")
            if not await uow.memory.edit(prefix, key, clean):
                raise AppError("not_found", 404, "Not bulunamadı")
            await uow.audit.append(action, resource="note", actor_type="user", detail={"by": actor.subject})

    async def _forget(self, actor: Principal, prefix: str, key: str | None, action: str) -> int:
        async with self._scope(actor.tenant_id) as uow:
            removed = await uow.memory.forget(prefix, key)
            if key is not None and not removed:
                raise AppError("not_found", 404, "Not bulunamadı")
            await uow.audit.append(action, resource="note" if key else "all", actor_type="user",
                                   detail={"by": actor.subject, "count": removed})
            return removed

    async def mine(self, actor: Principal) -> list[tuple[str, str, datetime, str]]:
        async with self._scope(actor.tenant_id) as uow:
            rows = await uow.memory.notes_under(self._mine(actor), LIST_MAX)
        return [(f"{scope}.{key}", note, at, assistant) for scope, key, note, at, assistant in rows]

    async def edit_mine(self, actor: Principal, note_id: str, note: str) -> None:
        prefix, key = self._my_note(actor, note_id)
        await self._edit(actor, prefix, key, note, "memory.user_edited")

    async def forget_mine(self, actor: Principal, note_id: str | None = None) -> int:
        if note_id is not None:
            prefix, key = self._my_note(actor, note_id)
            return await self._forget(actor, prefix, key, "memory.user_forgotten")
        async with self._scope(actor.tenant_id) as uow:
            removed = await uow.memory.forget_under(self._mine(actor))
            await uow.audit.append("memory.user_forgotten", resource="all", actor_type="user",
                                   detail={"by": actor.subject, "count": removed})
            return removed

    async def is_off(self, actor: Principal) -> bool:
        async with self._scope(actor.tenant_id) as uow:
            return await uow.memory.is_off(_prefix(settings_namespace(actor.tenant_id, actor.subject)), SETTINGS_KEY)

    async def set_off(self, actor: Principal, *, off: bool) -> None:
        async with self._scope(actor.tenant_id) as uow:
            await uow.memory.set_off(_prefix(settings_namespace(actor.tenant_id, actor.subject)), SETTINGS_KEY, off=off)
            await uow.audit.append("memory.user_setting", resource="settings", actor_type="user",
                                   detail={"by": actor.subject, "off": off})

    async def of_assistant(self, actor: Principal, slug: str) -> list[tuple[str, str, datetime]]:
        return await self._list(actor, self._shared(actor, slug))

    async def edit_assistant(self, actor: Principal, slug: str, key: str, note: str) -> None:
        await self._edit(actor, self._shared(actor, slug), key, note, "memory.assistant_edited")

    async def forget_assistant(self, actor: Principal, slug: str, key: str | None = None) -> int:
        return await self._forget(actor, self._shared(actor, slug), key, "memory.assistant_forgotten")
