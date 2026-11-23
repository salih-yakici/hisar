"""knowledge sözleşme testlerinin ortak yardımcıları: koleksiyon kurma (kurum işleminde, knowledge deposuyla), dokümanı
alma hattının bıraktığı hâle getirme (durum + parçalar) ve Postgres tarafında testin kurduğu koleksiyonları silme
(paylaşılan veritabanı; tohum kurumlarda iz kalmasın — dokümanlar ve parçalar bileşik FK ile birlikte gider)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from hisar_core.db import tenant_session
from modules.knowledge.adapters.pg_vector_index import PgVectorIndex
from modules.knowledge.contract import Collection, Document, DocumentSection, DocumentStatus
from modules.knowledge.domain.chunking import Chunk


def code(e: pytest.ExceptionInfo) -> tuple[str, int]:
    return e.value.code, e.value.status


class Made:
    """Testin kurduğu koleksiyonlar: `new` depoyla kurar, `track` servisle kurulanı silinecekler listesine ekler."""

    def __init__(self, side) -> None:
        self._side, self.ids = side, []

    def track(self, tenant: UUID, collection_id: UUID) -> None:
        self.ids.append((tenant, collection_id))

    async def new(self, tenant: UUID | None = None, name: str | None = None, groups: tuple[str, ...] = (), *,
                  view: tuple[str, ...] = (), edit: tuple[str, ...] = (), delete: tuple[str, ...] = (),
                  api_access: bool = False) -> Collection:
        tenant = tenant or self._side.acme
        async with self._side.scope(tenant) as uow:
            cid = await uow.collections.create(name or f"Sözleşme {uuid4().hex[:10]}", None, groups, api_access=api_access,
                                               view=view, edit=edit, delete=delete)
            self.track(tenant, cid)
            return await uow.collections.get(cid)

    async def document(self, collection: Collection, filename: str | None = None, *,
                       status: DocumentStatus = DocumentStatus.READY, sections: tuple[str, ...] = (),
                       acl: tuple[str, ...] = (), size: int = 10,
                       rows: tuple[DocumentSection, ...] | None = None) -> Document:
        """Doküman satırı (depoyla) ve alma hattının sonucu: durum, sırayla parçalar (`rows`; verilmezse `sections`
        metinleri başlık `Madde n`, sayfa n ile)."""
        doc_id, tenant = uuid4(), collection.tenant_id
        filename = filename or f"belge-{doc_id.hex[:8]}.md"
        async with self._side.scope(tenant) as uow:
            await uow.documents.create(doc_id, collection.id, filename, "text/markdown",
                                       f"t/{tenant}/c/{collection.id}/d/{doc_id}/v1", size, "0" * 64, None)
        if rows is None:
            rows = tuple(DocumentSection((f"Madde {i + 1}",), i + 1, i + 1, body) for i, body in enumerate(sections))
        if self._side.fake:
            w = self._side.world
            w.documents[doc_id] = replace(w.documents[doc_id], status=status, chunk_count=len(rows))
            w.document_sections[doc_id] = [(r, acl) for r in rows]
        else:
            async with tenant_session(self._side.sessions, tenant) as s:
                await s.execute(text("UPDATE documents SET status = :s WHERE tenant_id = :t AND id = :id"),
                                {"s": status.value, "t": tenant, "id": doc_id})
                await PgVectorIndex(s, tenant).replace(
                    doc_id, collection.id, 1, acl, [Chunk(r.content, r.heading_path, r.page_from, r.page_to)
                                                    for r in rows], [[0.1] * 1024 for _ in rows], "sozlesme")
        async with self._side.scope(tenant) as uow:
            return await uow.documents.get(doc_id)


@asynccontextmanager
async def made(side) -> AsyncIterator[Made]:
    m = Made(side)
    try:
        yield m
    finally:
        if not side.fake:
            for tenant, cid in m.ids:
                async with side.scope(tenant) as uow:
                    await uow.collections.delete(cid)
