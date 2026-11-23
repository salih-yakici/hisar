"""knowledge sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from __future__ import annotations

import random
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.knowledge.contract import (
    Collection,
    Document,
    DocumentInfo,
    DocumentStatus,
    DocumentText,
    DocumentUnreadable,
    Passage,
    acl_groups,
)
from tests.contracts.core.fakes import FakeGroupRefs, now, queued, tree

if TYPE_CHECKING:
    from tests.portal_api.fakes import FakeWorld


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
               and d.collection in collection_ids and len(c.content) >= min_chars
               and not c.content.startswith(("| ", "Dipnot: "))]
        random.shuffle(out)
        return out[:limit]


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


class FakeObjectStore:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.fail = False

    async def put(self, key, file, size, content_type):
        if self.fail:
            raise AppError("storage_unavailable", 502, "x")
        file.seek(0)
        self.objects[key] = file.read()

    async def delete_prefix(self, prefix):
        if self.fail:
            raise AppError("storage_unavailable", 502, "x")
        keys = [k for k in self.objects if k.startswith(prefix)]
        for k in keys:
            del self.objects[k]
        return len(keys)


class FakeIngestQueue:
    """İndeksleme işleri (`world.jobs` üzerinde görünüm) ve sıradaki yerleri."""

    def __init__(self, world: FakeWorld) -> None:
        self._w = world

    @property
    def jobs(self) -> list[tuple[UUID, UUID, int]]:
        return queued(self._w, "knowledge.ingest", UUID, UUID, int)

    async def positions(self, jobs):
        order = [(d, v) for _, d, v in self.jobs]
        return {j: order.index(j) + 1 for j in jobs if j in order}


class FakeSearchGateway:
    """rag-service yerine: çağrıları kaydeder, sabit bir sonuç döner. Arama metni ve `top_k` rag-service'in uç
    doğrulamasıyla aynı kurala bağlı (`validation_error` 422)."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.down = False

    async def search(self, collection_ids, query, top_k, caller_key):
        from modules.knowledge.contract import SearchHit
        from modules.knowledge.domain.search import clean_query

        if self.down:
            raise AppError("search_unavailable", 502, "kapalı")
        clean_query(query)
        if not 1 <= top_k <= 50:                       # rag-service `SearchIn.top_k`
            raise AppError("validation_error", 422, "top_k 1–50")
        # Kurum ve gruplar istekte yok (SG F0): rag-service anahtardan çözer; testler grubu anahtarın kaydından okur
        self.calls.append({"collection_ids": collection_ids, "query": query, "top_k": top_k, "caller_key": caller_key})
        return [SearchHit("Yıllık izin on dört gündür.", uuid4(), "izin.md", ("İzin", "Madde 3"), 2, 2, 0.0328)]


def refresh_chunk_acl(world: FakeWorld, collection: Collection) -> None:
    """Parçalardaki erişim grubu kopyası koleksiyondan (Postgres: `VectorIndex.set_acl`, aynı işlemde)."""
    acl = acl_groups(collection)
    world.chunk_acl[collection.id] = acl
    for d in [d for d in world.documents.values() if d.collection_id == collection.id]:
        if d.id in world.document_sections:
            world.document_sections[d.id] = [(r, acl) for r, _ in world.document_sections[d.id]]


_TIERS = ("allowed_groups", "view_groups", "edit_groups", "delete_groups")


class FakeCollectionGroupRefs(FakeGroupRefs):
    """Koleksiyonun dört kademesinde (kullanır / görür / düzenler / siler) grup yolu ve alt yolları; `sole_use` yalnızca
    kullanır listesi. Temizlenen koleksiyonun parça ACL kopyası yenilenir; `granted` ada göre sıralı."""

    kind = "collection"

    def _records(self):
        return {i: c for i, c in self._w.collections.items() if c.tenant_id == self._t}

    def _store(self, changed):
        self._w.collections.update(changed)

    @staticmethod
    def _uses(c, path):
        return any(tree(g, path) for t in _TIERS for g in getattr(c, t))

    async def count(self, path):
        return sum(self._uses(c, path) for c in self._records().values())

    async def remove(self, path):
        changed = {k: replace(c, updated_at=now(), **{t: tuple(g for g in getattr(c, t) if not tree(g, path))
                                                      for t in _TIERS})
                   for k, c in self._records().items() if self._uses(c, path)}
        self._store(changed)
        for c in changed.values():
            refresh_chunk_acl(self._w, c)
        return len(changed)

    async def granted(self, groups):
        return sorted(await super().granted(groups), key=lambda r: r.name)


class FakeDocumentReader:
    """`DocumentReader`: yalnızca metin türleri (MD, TXT). Tür uzantı (büyük / küçük harf fark etmez) ve içerikle
    (NUL baytı yok, UTF-8) tanınır; bozuk UTF-8 Türkçe kod sayfasıyla (cp1254) okunur; metin olduğu gibi, sonundaki
    boşluk atılır. Diğer türler `DocumentUnreadable("parse_failed")` (ayrıştırıcı yok)."""

    _TEXT = {".md": "md", ".markdown": "md", ".txt": "txt"}

    def detect(self, filename, file):
        name = filename.rsplit("/", 1)[-1].lower()
        kind = self._TEXT.get(name[name.rfind("."):] if "." in name else "")
        file.seek(0)
        head = file.read(8192)
        file.seek(0)
        if kind is None or b"\x00" in head:
            return None
        try:
            head.decode("utf-8")
        except UnicodeDecodeError as exc:
            if exc.start < len(head) - 3:
                return None
        return kind

    def plain_text(self, kind, data):
        if kind not in ("md", "txt"):
            raise DocumentUnreadable("parse_failed")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("cp1254", errors="replace")
        return text.strip()
