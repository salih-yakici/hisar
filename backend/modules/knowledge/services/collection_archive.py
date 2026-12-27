"""Koleksiyon arşivi (YT3 K12 b, K13; asistan arşivinin eşi — AR, ADR-074): kalıcı silme yalnızca arşivden.

Arşivdeki koleksiyon aramada, asistanlarda, sohbette ve genel API'de kullanılmaz (arama SQL'i ve harness süzgeci
`archived_at`'a bakar), yükleme reddedilir, dokümanları durur; arşivden çıkınca hepsi geri gelir. Alım süren doküman
varken (pending / processing) arşivlenmez ve kalıcı silinmez: iş yarıda kalmaz.

Kalıcı silme `knowledge.collections.delete` (sahip) ya da kaynakta `siler` kademesi. Kademeyle gelen silme kurumda
dört göz açıksa (`ApprovalRules.any`) değişiklik isteği olur (`resource_delete`); onaylanınca aynı çağrı onaylayanın
adıyla, istekteki parmak iziyle (hedef değiştiyse geçersiz) yürür, karar silmeyle aynı işlemde yazılır.
Giden veri bugünkü gibi: koleksiyon, dokümanlar, parçalar (aynı işlem), ham dosyalar (işlem sonrası; başarısızsa
süpürücü), bağlar olayla.
"""
from __future__ import annotations

import logging
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from hisar_core.resource_access import Level
from modules.knowledge.contract import (
    Collection,
    CollectionDeleted,
    CollectionImpact,
    audit_actor,
    require_level,
)
from modules.knowledge.domain.documents.keys import collection_prefix
from modules.knowledge.ports import ArchiveScope, CollectionUsage, RawDocuments
from modules.platform.contract import (
    ChangeKind,
    ChangeRequest,
    ChangeStatus,
    PendingApprovalError,
    Proposal,
    change,
    decided_audit,
    digest,
)

log = logging.getLogger("hisar.collections")
RESOURCE_DELETE = ChangeKind.RESOURCE_DELETE


class CollectionArchive:
    def __init__(self, scope: ArchiveScope, store: RawDocuments, usage: CollectionUsage) -> None:
        self._scope, self._store, self._usage = scope, store, usage

    async def impact(self, actor: Principal, collection_id: UUID) -> CollectionImpact:
        async with self._scope(actor.tenant_id) as uow:
            c = require_level(actor, await uow.collections.get(collection_id), Level.EDIT)
            trashed = len(await uow.documents.trash(collection_id))
        return CollectionImpact(await self._usage.assistants(actor.tenant_id, collection_id), c.document_count,
                                _busy(c), trashed)

    async def archive(self, actor: Principal, collection_id: UUID) -> None:
        async with self._scope(actor.tenant_id) as uow:
            c = require_level(actor, await uow.collections.get(collection_id), Level.EDIT)
            if c.archived_at is not None:
                return
            if busy := _busy(c):
                raise AppError("collection_busy", 409, f"Koleksiyonda işlenen doküman var ({busy}); bitmesini bekle",
                               [{"field": "busy_documents", "issue": str(busy)}])
            await uow.collections.set_archived(collection_id, actor.subject)
            await uow.audit.append("collection.archived", resource=str(collection_id), actor_type=audit_actor(actor),
                                   detail={"by": actor.subject, "name": c.name, "documents": c.document_count})

    async def unarchive(self, actor: Principal, collection_id: UUID) -> None:
        async with self._scope(actor.tenant_id) as uow:
            c = require_level(actor, await uow.collections.get(collection_id), Level.EDIT)
            if c.archived_at is None:
                return
            await uow.collections.set_archived(collection_id, None)
            await uow.audit.append("collection.unarchived", resource=str(collection_id),
                                   actor_type=audit_actor(actor), detail={"by": actor.subject, "name": c.name})

    async def delete(self, actor: Principal, collection_id: UUID, approved: ChangeRequest | None = None) -> None:
        """Kalıcı silme: yalnızca arşivden; alım süren doküman varsa engellenir. `approved` onaylanmış istek."""
        module = actor.can(Perm.COLLECTIONS_DELETE)
        assistants = await self._usage.assistants(actor.tenant_id, collection_id)
        pending: PendingApprovalError | None = None
        async with self._scope(actor.tenant_id) as uow:
            current = await uow.collections.get(collection_id)
            if approved is None:
                c = require_level(actor, current, Level.VIEW if module else Level.DELETE)  # 404 önce, sonra 403
            else:
                if current is None:
                    raise AppError("not_found", 404, "Koleksiyon bulunamadı")
                c = current
                if approved.fingerprint != _fingerprint(c):
                    raise AppError("change_request_stale", 409, "Koleksiyon istekten sonra değişti; yeniden iste")
            if c.archived_at is None:
                raise AppError("collection_not_archived", 409, "Önce arşivle; kalıcı silme yalnızca arşivden")
            if busy := _busy(c):
                raise AppError("collection_delete_blocked", 409, "Koleksiyonda işlenen doküman var; bitmesini bekle",
                               [{"field": "busy_documents", "issue": str(busy)}])
            trashed = len(await uow.documents.trash(collection_id))
            summary = {"name": c.name, "documents": c.document_count, "trashed_documents": trashed,
                       "assistants": list(assistants)}
            if approved is None and not module and (await uow.approvals.rules()).any:
                pending = await uow.approvals.propose(actor.subject, Proposal(
                    RESOURCE_DELETE, str(collection_id), c.name, {"resource": "collection", "id": str(collection_id)},
                    _fingerprint(c), [change("documents", c.document_count, 0),
                                      change("assistants", list(assistants), [])]))
            else:
                if approved is not None:                       # karar silmeyle aynı işlemde (CY2 K6)
                    await uow.approvals.decide(approved.id, ChangeStatus.APPROVED, actor.subject, None)
                await uow.collections.delete(collection_id)    # dokümanlar + parçalar aynı işlemde
                # Başka modüllerdeki bağlar (asistan, konuşma) olayla, aynı transaction'da (FK yerine, HS)
                await uow.events.publish(CollectionDeleted(actor.tenant_id, collection_id))
                who = decided_audit(actor, approved) if approved is not None else {"by": actor.subject}
                await uow.audit.append("collection.deleted", resource=str(collection_id),
                                       actor_type=audit_actor(actor),
                                       detail={**who, **summary, "via": "module" if module else "resource"})
        if pending is not None:
            raise pending
        # Ham dosyalar işlem sonrası; başarısızsa süpürücü toplar (docs/02 › Silme davranışı)
        try:
            await self._store.delete_prefix(collection_prefix(actor.tenant_id, collection_id))
        except AppError:
            log.warning("storage.delete_deferred", extra={"collection_id": str(collection_id)})


def _busy(c: Collection) -> int:
    """Alımı süren doküman (pending / processing): sayımlar Silinenler hariç."""
    return c.document_count - c.ready_count - c.failed_count


def _fingerprint(c: Collection) -> str:
    """Dört göz: onay anında koleksiyon istek anındakiyle aynı mı (arşiv, siler grubu, doküman sayısı)."""
    return digest({"archived_at": c.archived_at, "delete_groups": list(c.delete_groups),
                   "documents": c.document_count})
