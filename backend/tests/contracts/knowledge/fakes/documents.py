"""knowledge sözleşme sahtesi: `FakeDocuments` (paket: `tests/contracts/knowledge/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

from hisar_core.errors import AppError
from modules.knowledge.contract import (
    Document,
    DocumentStatus,
)
from tests.contracts.core.fakes import now

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeDocuments:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self):
        return [d for d in self._w.documents.values() if d.tenant_id == self._t]

    async def list(self, collection_id):
        return [d for d in self._mine() if d.collection_id == collection_id and d.deleted_at is None]

    async def trash(self, collection_id):
        return sorted((d for d in self._mine() if d.collection_id == collection_id and d.deleted_at is not None),
                      key=lambda d: d.deleted_at, reverse=True)

    async def soft_delete(self, document_id, actor):
        d = await self.get(document_id)
        if d and d.deleted_at is None:
            self._w.documents[document_id] = replace(d, deleted_at=now(), updated_at=now())

    async def restore(self, document_id):
        d = await self.get(document_id)
        if d and d.deleted_at is not None:
            self._w.documents[document_id] = replace(d, deleted_at=None, updated_at=now())

    async def get(self, document_id):
        d = self._w.documents.get(document_id)
        return d if d and d.tenant_id == self._t else None

    async def get_by_filename(self, collection_id, filename, *, lock=False):
        return next((d for d in self._mine() if d.collection_id == collection_id and d.filename == filename), None)

    async def count_in_collection(self, collection_id):
        return len(await self.list(collection_id))

    async def create(self, document_id, collection_id, filename, mime_type, object_key, size_bytes, sha256, uploaded_by):
        if await self.get_by_filename(collection_id, filename):
            raise AppError("document_conflict", 409, "x")
        self._w.documents[document_id] = Document(document_id, self._t, collection_id, filename, mime_type,
                                                  object_key, size_bytes, sha256, 1, DocumentStatus.PENDING,
                                                  None, None, 0, now(), now())

    async def new_version(self, document_id, expected_version, mime_type, object_key, size_bytes, sha256, uploaded_by):
        d = await self.get(document_id)
        if d is None or d.version != expected_version:
            raise AppError("document_conflict", 409, "x")
        self._w.documents[document_id] = replace(d, version=d.version + 1, mime_type=mime_type, object_key=object_key,
                                                 size_bytes=size_bytes, sha256=sha256, status=DocumentStatus.PENDING,
                                                 error=None, updated_at=now())

    async def delete(self, document_id):
        if await self.get(document_id):
            del self._w.documents[document_id]

    async def sections(self, document_id, groups, limit):
        d = await self.get(document_id)
        rows = self._w.document_sections.get(document_id, []) if d and d.deleted_at is None else []
        return [r for r, acl in rows if groups is None or not acl or set(acl) & set(groups)][:limit]
