from __future__ import annotations

import logging
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.knowledge.contract import Collection, CollectionDeleted, audit_actor, can_view
from modules.knowledge.domain.collection import clean_description, clean_groups, clean_name
from modules.knowledge.domain.documents.keys import collection_prefix
from modules.knowledge.ports import KnowledgeScope, RawDocuments

log = logging.getLogger("hisar.collections")


class CollectionsService:
    """`Collections` sözleşmesinin uygulaması (docs/03); görünürlük kuralı sözleşmede (`can_view`)."""

    def __init__(self, scope: KnowledgeScope, store: RawDocuments) -> None:
        self._scope, self._store = scope, store

    async def list(self, actor: Principal) -> list[Collection]:
        async with self._scope(actor.tenant_id) as uow:
            return [c for c in await uow.collections.list() if can_view(actor, c)]

    async def get(self, actor: Principal, collection_id: UUID) -> Collection:
        async with self._scope(actor.tenant_id) as uow:
            return _visible(actor, await uow.collections.get(collection_id))

    async def create(self, actor: Principal, name: str, description: str | None, groups: list[str],
                     api_access: bool = False) -> Collection:
        actor.require(Perm.COLLECTIONS_MANAGE)
        name, description = clean_name(name), clean_description(description)
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            groups_ = clean_groups(groups, limits[Limit.RESOURCE_GROUPS_MAX])
            limit = limits[Limit.COLLECTIONS_PER_TENANT]
            if await uow.collections.count() >= limit:
                raise AppError("collection_limit_reached", 409, f"Koleksiyon sınırı ({limit}) dolu")
            collection_id = await uow.collections.create(name, description, groups_, api_access)
            await uow.audit.append("collection.created", resource=str(collection_id), actor_type=audit_actor(actor),
                                   detail={"by": actor.subject, "groups": list(groups_), "api_access": api_access})
            created = await uow.collections.get(collection_id)
        assert created is not None
        return created

    async def update(self, actor: Principal, collection_id: UUID, name: str | None, description: str | None,
                     groups: list[str] | None, *, description_set: bool, api_access: bool | None = None) -> Collection:
        actor.require(Perm.COLLECTIONS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            current = _visible(actor, await uow.collections.get(collection_id))
            new_groups = (clean_groups(groups, (await uow.effective_limits())[Limit.RESOURCE_GROUPS_MAX])
                          if groups is not None else current.allowed_groups)
            await uow.collections.update(
                collection_id,
                clean_name(name) if name is not None else current.name,
                clean_description(description) if description_set else current.description,
                new_groups,
                api_access,
            )
            detail = {"by": actor.subject, "old_groups": list(current.allowed_groups), "groups": list(new_groups)}
            if api_access is not None and api_access != current.api_access:
                detail["api_access"] = api_access                       # genel API'ye açma / kapama denetimde
            await uow.audit.append("collection.updated", resource=str(collection_id), actor_type=audit_actor(actor),
                                   detail=detail)
            updated = await uow.collections.get(collection_id)
        assert updated is not None
        return updated

    async def delete(self, actor: Principal, collection_id: UUID) -> None:
        actor.require(Perm.COLLECTIONS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            current = _visible(actor, await uow.collections.get(collection_id))
            await uow.collections.delete(collection_id)        # dokümanlar + parçalar aynı işlemde
            # Başka modüllerdeki bağlar (asistan, konuşma) olayla, aynı transaction'da (FK yerine, HS)
            await uow.events.publish(CollectionDeleted(actor.tenant_id, collection_id))
            await uow.audit.append("collection.deleted", resource=str(collection_id), actor_type=audit_actor(actor),
                                   detail={"by": actor.subject, "documents": current.document_count})
        # Ham dosyalar işlem sonrası; başarısızsa süpürücü toplar (docs/02 › Silme davranışı)
        try:
            await self._store.delete_prefix(collection_prefix(actor.tenant_id, collection_id))
        except AppError:
            log.warning("storage.delete_deferred", extra={"collection_id": str(collection_id)})


def _visible(actor: Principal, collection: Collection | None) -> Collection:
    if collection is None or not can_view(actor, collection):
        raise AppError("not_found", 404, "Koleksiyon bulunamadı")
    return collection
