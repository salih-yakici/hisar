"""knowledge sözleşme sahtesi: `FakeCollections` (paket: `tests/contracts/knowledge/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.knowledge.contract import (
    Collection,
    DocumentStatus,
    acl_groups,
)
from tests.contracts.core.fakes import now

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeCollections:
    """Kiracı süzgeci RLS gibi: başka kiracının koleksiyonu yokmuş gibi davranır (güncelleme, arşiv ve silme sessizce
    etkisiz). Koleksiyonun parça ACL kopyası (`chunks.acl_groups`) güncellemeyle aynı anda yenilenir."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _with_counts(self, c: Collection) -> Collection:
        docs = [d for d in self._w.documents.values() if d.collection_id == c.id and d.deleted_at is None]
        return replace(c, document_count=len(docs), ready_count=sum(d.status is DocumentStatus.READY for d in docs),
                       failed_count=sum(d.status is DocumentStatus.FAILED for d in docs),
                       total_bytes=sum(d.size_bytes for d in docs))

    def _mine(self, collection_id):
        c = self._w.collections.get(collection_id)
        return c if c and c.tenant_id == self._t else None

    async def ids(self):
        return {i for i, c in self._w.collections.items() if c.tenant_id == self._t}

    async def list(self):
        return [self._with_counts(c) for c in self._w.collections.values() if c.tenant_id == self._t]

    async def get(self, collection_id):
        c = self._w.collections.get(collection_id)
        return self._with_counts(c) if c and c.tenant_id == self._t else None

    async def count(self):
        return sum(c.tenant_id == self._t for c in self._w.collections.values())

    def _taken(self, name, except_id=None):
        return any(c.tenant_id == self._t and c.name == name and c.id != except_id for c in self._w.collections.values())

    async def create(self, name, description, groups, api_access=False, *, view=(), edit=(), delete=()):
        if self._taken(name):
            raise AppError("collection_name_taken", 409, "x")
        c = Collection(uuid4(), self._t, name, description, tuple(groups), now(), now(), api_access=api_access,
                       view_groups=tuple(view), edit_groups=tuple(edit), delete_groups=tuple(delete))
        self._w.collections[c.id] = c
        return c.id

    async def update(self, collection_id, name, description, groups, api_access=None, *, view=None, edit=None,
                     delete=None):
        if self._taken(name, collection_id):
            raise AppError("collection_name_taken", 409, "x")
        if (c := self._mine(collection_id)) is None:
            return
        c = replace(
            c, name=name, description=description, allowed_groups=tuple(groups), updated_at=now(),
            api_access=c.api_access if api_access is None else api_access,
            view_groups=c.view_groups if view is None else tuple(view),
            edit_groups=c.edit_groups if edit is None else tuple(edit),
            delete_groups=c.delete_groups if delete is None else tuple(delete))
        self._w.collections[collection_id] = c
        refresh_chunk_acl(self._w, c)

    async def set_archived(self, collection_id, actor):
        if (c := self._mine(collection_id)) is None:
            return
        self._w.collections[collection_id] = replace(c, archived_at=now() if actor else None, updated_at=now())

    async def delete(self, collection_id):
        if (c := self._w.collections.get(collection_id)) and c.tenant_id == self._t:
            del self._w.collections[collection_id]
            for d in [d for d in self._w.documents.values() if d.collection_id == collection_id]:
                del self._w.documents[d.id]       # bileşik FK CASCADE


def refresh_chunk_acl(world: FakeWorld, collection: Collection) -> None:
    """Parçalardaki erişim grubu kopyası koleksiyondan (Postgres: `VectorIndex.set_acl`, aynı işlemde)."""
    acl = acl_groups(collection)
    world.chunk_acl[collection.id] = acl
    for d in [d for d in world.documents.values() if d.collection_id == collection.id]:
        if d.id in world.document_sections:
            world.document_sections[d.id] = [(r, acl) for r, _ in world.document_sections[d.id]]
