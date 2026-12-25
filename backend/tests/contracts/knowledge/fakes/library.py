"""knowledge sözleşme sahtesi: `FakeLibrary` (paket: `tests/contracts/knowledge/fakes/__init__.py`)."""
from __future__ import annotations

import random
from dataclasses import dataclass
from uuid import UUID

from modules.knowledge.contract import (
    DocumentInfo,
    DocumentText,
    Passage,
)


@dataclass(frozen=True)
class _Collection:
    tenant: UUID
    name: str
    groups: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Document:
    tenant: UUID
    collection: UUID
    filename: str
    page_count: int | None = None
    ready: bool = True


@dataclass(frozen=True)
class _Chunk:
    document: UUID
    ordinal: int
    content: str
    heading: tuple[str, ...] = ()
    page_from: int | None = None
    page_to: int | None = None
    acl: tuple[str, ...] = ()
    active: bool = True


def _allowed(acl: tuple[str, ...], groups: tuple[str, ...]) -> bool:
    return not acl or bool(set(acl) & set(groups))


def _last_page(c: _Chunk) -> int | None:
    return c.page_to if c.page_to is not None else c.page_from


class FakeLibrary:
    """`Library`: koleksiyon ACL'i (boş = herkese açık), yalnızca hazır doküman, etkin parça, parça ACL'i, sayfa
    aralığı. Koleksiyon adına, dosya adına ve parça sırasına göre sıralı; kiracılar ayrıdır."""

    def __init__(self) -> None:
        self.collections: dict[UUID, _Collection] = {}
        self.documents: dict[UUID, _Document] = {}
        self.chunks: list[_Chunk] = []

    def _in_tenant(self, tenant_id: UUID, ids: tuple[UUID, ...] | None = None) -> list[tuple[UUID, _Collection]]:
        rows = [(i, c) for i, c in self.collections.items() if c.tenant == tenant_id and (ids is None or i in ids)]
        return sorted(rows, key=lambda r: r[1].name)

    def _active(self, document_id: UUID) -> list[_Chunk]:
        return sorted((c for c in self.chunks if c.document == document_id and c.active), key=lambda c: c.ordinal)

    async def visible_collections(self, tenant_id: UUID, groups: tuple[str, ...],
                                  requested: tuple[UUID, ...] | None) -> tuple[UUID, ...]:
        return tuple(i for i, c in self._in_tenant(tenant_id, requested) if _allowed(c.groups, groups))

    async def collection_grants(self, tenant_id: UUID,
                                collection_ids: tuple[UUID, ...]) -> tuple[tuple[UUID, ...], tuple[str, ...]]:
        rows = self._in_tenant(tenant_id, collection_ids)
        return tuple(i for i, _ in rows), tuple(dict.fromkeys(g for _, c in rows for g in c.groups))

    async def collection_names(self, tenant_id: UUID, collection_ids: tuple[UUID, ...]) -> tuple[str, ...]:
        return tuple(c.name for _, c in self._in_tenant(tenant_id, collection_ids))

    async def list_documents(self, tenant_id: UUID, collection_ids: tuple[UUID, ...]) -> list[DocumentInfo]:
        docs = [(i, d) for i, d in self.documents.items()
                if d.tenant == tenant_id and d.collection in collection_ids and d.ready]
        return [DocumentInfo(i, d.collection, d.filename, d.page_count, len(self._active(i)))
                for i, d in sorted(docs, key=lambda r: r[1].filename)][:200]

    async def read_document(self, tenant_id: UUID, collection_ids: tuple[UUID, ...], groups: tuple[str, ...],
                            document_id: UUID, page_from: int | None, page_to: int | None) -> DocumentText | None:
        d = self.documents.get(document_id)
        if d is None or d.tenant != tenant_id or d.collection not in collection_ids or not d.ready:
            return None
        sections = tuple(
            (c.heading, c.page_from, c.content) for c in self._active(document_id)
            if _allowed(c.acl, groups)
            and (page_from is None or _last_page(c) is not None and _last_page(c) >= page_from)
            and (page_to is None or (c.page_from is not None and c.page_from <= page_to)))[:400]
        if not sections:
            return None
        return DocumentText(DocumentInfo(document_id, d.collection, d.filename, d.page_count, len(sections)),
                            sections)

    async def sample_passages(self, tenant_id: UUID, collection_ids: tuple[UUID, ...], min_chars: int,
                              limit: int) -> list[Passage]:
        out = [Passage(c.document, d.filename, c.heading, c.content) for c in self.chunks
               if c.active and (d := self.documents[c.document]).tenant == tenant_id and d.ready
               and d.collection in collection_ids]
        plain = [p for p in out if len(p.content) >= min_chars and not p.content.startswith(("| ", "Dipnot: "))]
        out = plain or out
        random.shuffle(out)
        # Sınırı karşılayanlar kendi içinde rastgele önce, kısalar uzundan kısaya
        return sorted(out, key=lambda p: -min(len(p.content), min_chars))[:limit]
