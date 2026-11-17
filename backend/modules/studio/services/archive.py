"""Asistan arşivi (AR, ADR-074): silme yerine pasife alma; kalıcı silme yalnızca arşivden ve engeller yokken.

Arşivdeki asistan hiçbir kanalda çalışmaz (katalog okuması, harness çözücüsü ve portal sohbeti reddeder), konuşmaları
okunur kalır, analitik ve denetim kaydı adıyla durur. Süren iş varken (kuyrukta / çalışan / onay bekleyen koşu)
arşivlenmez; istenirse koşular iptal edilip arşivlenir. Kalıcı silmede giden veri değişmedi (K2: konuşmalar da).
"""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.studio.contract import AssistantDeleted, AssistantSlugRetired
from modules.studio.domain.assistant import found
from modules.studio.ports import StudioScope

API_WINDOW_DAYS = 30


@dataclass(frozen=True)
class ArchiveImpact:
    """Arşivlemeden / silmeden önce gösterilen etki (uyarı; yalnızca `busy_runs` arşivi engeller)."""
    busy_runs: int
    tasks: int
    delegated_by: tuple[str, ...]
    embed_enabled: bool
    api_calls_30d: int


class AssistantArchive:
    def __init__(self, scope: StudioScope) -> None:
        self._scope = scope

    async def impact(self, actor: Principal, assistant_id: UUID) -> ArchiveImpact:
        actor.require(Perm.ASSISTANTS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            a = found(await uow.assistants.get(assistant_id))
            return ArchiveImpact(await uow.workload.busy_runs(a.slug), await uow.workload.tasks_for(a.id),
                                 tuple(await uow.assistants.delegated_by(a.slug)),
                                 (await uow.embeds.get(a.id)).enabled,
                                 await uow.workload.api_calls(a.slug, API_WINDOW_DAYS))

    async def archive(self, actor: Principal, assistant_id: UUID, cancel_runs: bool = False) -> None:
        actor.require(Perm.ASSISTANTS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            a = found(await uow.assistants.get(assistant_id))
            if a.archived_at is not None:
                return
            busy = await uow.workload.busy_runs(a.slug)
            if busy and not cancel_runs:
                raise AppError("assistant_busy", 409, f"Asistanın süren işi var ({busy} koşu); bitmesini bekle ya da "
                               "koşuları iptal edip arşivle", [{"field": "busy_runs", "issue": str(busy)}])
            cancelled = await uow.workload.cancel_runs(a.slug) if busy else 0
            await uow.assistants.set_archived(assistant_id, actor.subject)
            await uow.audit.append("assistant.archived", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "slug": a.slug, "cancelled_runs": cancelled})

    async def unarchive(self, actor: Principal, assistant_id: UUID) -> None:
        actor.require(Perm.ASSISTANTS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            a = found(await uow.assistants.get(assistant_id))
            if a.archived_at is None:
                return
            await uow.assistants.set_archived(assistant_id, None)
            await uow.audit.append("assistant.unarchived", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "slug": a.slug})

    async def delete(self, actor: Principal, assistant_id: UUID) -> None:
        """Kalıcı silme (K1): yalnızca owner, yalnızca arşivdeki asistan; süren koşu, görev ya da onu alt asistan
        olarak kullanan asistan varsa engellenir."""
        actor.require(Perm.ASSISTANTS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            a = found(await uow.assistants.get(assistant_id))       # başka kurumunki 404 (varlığı sızmaz)
            actor.require(Perm.ASSISTANTS_DELETE)
            if a.archived_at is None:
                raise AppError("assistant_not_archived", 409, "Önce arşivle; kalıcı silme yalnızca arşivden")
            blockers = [("busy_runs", str(n)) for n in [await uow.workload.busy_runs(a.slug)] if n]
            blockers += [("tasks", str(n)) for n in [await uow.workload.tasks_for(a.id)] if n]
            blockers += [("delegated_by", name) for name in await uow.assistants.delegated_by(a.slug)]
            if blockers:
                raise AppError("assistant_delete_blocked", 409, "Asistan hâlâ kullanılıyor; önce bağları kaldır",
                               [{"field": f, "issue": v} for f, v in blockers])
            await uow.assistants.delete(assistant_id)
            # Konuşmalar ve geri bildirimler (conversations) olayla, aynı transaction'da (FK yerine, HS)
            await uow.events.publish(AssistantDeleted(actor.tenant_id, assistant_id))
            await uow.events.publish(AssistantSlugRetired(actor.tenant_id, assistant_id, a.slug))
            await uow.audit.append("assistant.deleted", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "slug": a.slug})
