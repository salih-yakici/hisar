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
from hisar_core.resource_access import Level
from modules.platform.contract import ChangeKind, ChangeRequest, ChangeStatus, Proposal, change, decided_audit, digest
from modules.studio.contract import Assistant, AssistantDeleted, AssistantSlugRetired, require_level
from modules.studio.domain.assistant import found
from modules.studio.domain.publish import require_fresh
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
        """Arşiv ve silme öncesi etki: `düzenler` (YT3)."""
        async with self._scope(actor.tenant_id) as uow:
            a = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT)
            return ArchiveImpact(await uow.workload.busy_runs(a.slug), await uow.workload.tasks_for(a.id),
                                 tuple(await uow.assistants.delegated_by(a.slug)),
                                 (await uow.embeds.get(a.id)).enabled,
                                 await uow.workload.api_calls(a.slug, API_WINDOW_DAYS))

    async def archive(self, actor: Principal, assistant_id: UUID, *, cancel_runs: bool = False) -> None:
        """Arşivle: `düzenler` ya da `studio.assistants.manage` (YT3)."""
        async with self._scope(actor.tenant_id) as uow:
            a = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT)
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
        async with self._scope(actor.tenant_id) as uow:
            a = require_level(actor, await uow.assistants.get(assistant_id), Level.EDIT)
            if a.archived_at is None:
                return
            await uow.assistants.set_archived(assistant_id, None)
            await uow.audit.append("assistant.unarchived", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "slug": a.slug})

    async def delete(self, actor: Principal, assistant_id: UUID, approved: ChangeRequest | None = None) -> None:
        """Kalıcı silme (K1; YT3 K12 a): yalnızca arşivdeki asistan; `studio.assistants.delete` (sahip) ya da asistanda
        `siler` kademesi. Süren koşu, görev ya da onu alt asistan olarak kullanan asistan varsa engellenir. Kademeyle
        gelen silme kurumda dört göz açıksa istek olur (`resource_delete`); `approved` onaylanmış istek."""
        module = actor.can(Perm.ASSISTANTS_DELETE)
        pending = None
        async with self._scope(actor.tenant_id) as uow:
            a = await uow.assistants.get(assistant_id)                 # başka kurumunki 404 (varlığı sızmaz)
            if approved is None:
                a = require_level(actor, a, Level.VIEW if module else Level.DELETE)   # izin: görür + kalıcı silme
            else:
                a = found(a)
                require_fresh(approved, _fingerprint(a))
            if a.archived_at is None:
                raise AppError("assistant_not_archived", 409, "Önce arşivle; kalıcı silme yalnızca arşivden")
            blockers = [("busy_runs", str(n)) for n in [await uow.workload.busy_runs(a.slug)] if n]
            blockers += [("tasks", str(n)) for n in [await uow.workload.tasks_for(a.id)] if n]
            blockers += [("delegated_by", name) for name in await uow.assistants.delegated_by(a.slug)]
            if blockers:
                raise AppError("assistant_delete_blocked", 409, "Asistan hâlâ kullanılıyor; önce bağları kaldır",
                               [{"field": f, "issue": v} for f, v in blockers])
            if approved is None and not module and (await uow.approvals.rules()).any:
                pending = await uow.approvals.propose(actor.subject, Proposal(
                    ChangeKind.RESOURCE_DELETE, str(assistant_id), a.name,
                    {"resource": "assistant", "id": str(assistant_id)}, _fingerprint(a),
                    [change("assistant", a.slug, None)]))
            else:
                if approved is not None:                 # karar silmeyle aynı işlemde (CY2 K6)
                    await uow.approvals.decide(approved.id, ChangeStatus.APPROVED, actor.subject, None)
                await uow.assistants.delete(assistant_id)
                # Konuşmalar ve geri bildirimler (conversations) olayla, aynı transaction'da (FK yerine, HS)
                await uow.events.publish(AssistantDeleted(actor.tenant_id, assistant_id))
                await uow.events.publish(AssistantSlugRetired(actor.tenant_id, assistant_id, a.slug))
                who = decided_audit(actor, approved) if approved is not None else {"by": actor.subject}
                await uow.audit.append("assistant.deleted", resource=str(assistant_id), actor_type="user",
                                       detail={**who, "slug": a.slug, "name": a.name,
                                               "via": "module" if module else "resource"})
        if pending is not None:
            raise pending


def _fingerprint(a: Assistant) -> str:
    """Dört göz: onay anında asistan istek anındakiyle aynı mı (arşiv, siler grubu, son değişiklik)."""
    return digest({"archived_at": a.archived_at, "delete_groups": list(a.delete_groups), "updated_at": a.updated_at})
