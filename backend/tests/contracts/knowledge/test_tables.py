"""knowledge tabloları: `KnowledgeTables` (portalın kiracı işlemine bağlanan fabrika), içindeki `CollectionRepository`,
`DocumentRepository` ve `GroupReferences` (koleksiyon kayıtlarındaki grup yolları), ayrıca `CollectionLookup` (ANAYASA
§9 sözleşme testi; DZ3 A1). Aynı testler sahte kapsama (`FakeCollections`, `FakeDocuments`,
`FakeCollectionGroupRefs`) ve Postgres'e (`PgKnowledgeTables`: `PgCollectionRepository`, `PgDocumentRepository`,
`PgCollectionGroupRefs`; RLS).

Kullanıcı tarafı — knowledge servisleri (koleksiyon, doküman, arşiv, arama), platform (grup silme: sayım ve temizlik
aynı işlemde), studio ve conversations (`CollectionLookup`: aynı işlemde hedef koleksiyon var mı) şuna dayanır:
- başka kurumun koleksiyonu ve dokümanı yokmuş gibi: okuma None / boş, güncelleme / arşiv / silme sessizce etkisiz;
- koleksiyon adı kurumda tekil (`collection_name_taken` 409, oluşturma ve yeniden adlandırma); liste oluşturma
  sırasıyla; sayımlar (doküman, hazır, hatalı, bayt) Silinenler hariç; kademe None → değişmez;
- koleksiyon güncellemesi ve grup temizliği parçaların ACL kopyasını aynı işlemde yeniler (arama süzgeci);
- doküman adı koleksiyonda tekil (`document_conflict` 409, Silinenler'dekiler dahil); yeni sürüm beklenen sürümle
  (yoksa `document_conflict` 409) ve durum `pending`'e döner; Silinenler'e taşınan liste ve sayımdan çıkar, parçaları
  okunmaz, Silinenler en yeni önce; geri alınınca hepsi döner; kalıcı silme parçalarla birlikte;
- `sections`: etkin parçalar sırayla, en çok `limit`; gruplar None → süzme yok, yoksa parça ACL'i;
- grup yolu ve alt yolları bütün kademelerde sayılır ve temizlenir; `sole_use` yalnızca kullanır listesine bakar;
  `granted` tam eşleşme, ada göre sıralı.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.contract import (
    CollectionLookup,
    CollectionRepository,
    DocumentRepository,
    DocumentStatus,
    KnowledgeTables,
)
from tests.contracts.knowledge.support import code, made


@asynccontextmanager
async def tables(side, tenant) -> AsyncIterator[KnowledgeTables]:
    """Postgres: fabrika (`PgKnowledgeTables`) açık bir kiracı oturumunda; sahte: kapsamın aynı alanları."""
    if side.fake:
        async with side.scope(tenant) as uow:
            yield SimpleNamespace(collections=uow.collections, documents=uow.documents,
                                  group_refs=next(r for r in uow.group_references if r.kind == "collection"))
        return
    async with tenant_session(side.sessions, tenant) as s:
        yield PgKnowledgeTables(s, tenant)


async def test_collection_repository(scope):
    async with made(scope) as m:
        first = await m.new(groups=("ik",), view=("yonetim",))
        second = await m.new(api_access=True)
        async with tables(scope, scope.acme) as t:
            repo: CollectionRepository = t.collections
            ids = await repo.ids()
            assert {first.id, second.id} <= ids and await repo.count() == len(ids)
            listed = [c.id for c in await repo.list()]
            assert set(listed) == ids and listed.index(first.id) < listed.index(second.id)
            got = await repo.get(first.id)
        assert (got.name, got.allowed_groups, got.view_groups, got.edit_groups, got.api_access, got.archived_at) == (
            first.name, ("ik",), ("yonetim",), (), False, None)
        assert (got.document_count, got.ready_count, got.failed_count, got.total_bytes) == (0, 0, 0, 0)

        for call in (lambda r: r.create(second.name, None, ()), lambda r: r.update(first.id, second.name, None, ())):
            with pytest.raises(AppError) as e:
                async with tables(scope, scope.acme) as t:
                    await call(t.collections)
            assert code(e) == ("collection_name_taken", 409)

        async with tables(scope, scope.acme) as t:
            await t.collections.update(first.id, "Yeni ad " + uuid4().hex[:6], "açıklama", ("ik", "hukuk"),
                                       api_access=None, edit=("editor",))
            changed = await t.collections.get(first.id)
            await t.collections.update(uuid4(), "Olmayan", None, ())              # olmayan: sessizce
        assert (changed.description, changed.allowed_groups, changed.view_groups, changed.edit_groups,
                changed.api_access) == ("açıklama", ("ik", "hukuk"), ("yonetim",), ("editor",), False)
        assert changed.updated_at >= got.updated_at

        await m.document(first, status=DocumentStatus.READY, size=10)
        await m.document(first, status=DocumentStatus.FAILED, size=5)
        await m.document(first, status=DocumentStatus.PENDING, size=7)
        trashed = await m.document(first, size=100)
        async with tables(scope, scope.acme) as t:
            await t.documents.soft_delete(trashed.id, "kc-acme")
            counted = await t.collections.get(first.id)
            await t.collections.set_archived(first.id, "kc-acme")
            archived = await t.collections.get(first.id)
        assert (counted.document_count, counted.ready_count, counted.failed_count, counted.total_bytes) == (3, 1, 1, 22)
        assert archived.archived_at is not None

        async with tables(scope, scope.globex) as t:                             # başka kurum
            assert await t.collections.get(first.id) is None and first.id not in await t.collections.ids()
            await t.collections.update(first.id, "Ele geçirildi", None, ())
            await t.collections.set_archived(first.id, None)
            await t.collections.delete(first.id)
        async with tables(scope, scope.acme) as t:
            still = await t.collections.get(first.id)
            assert (still.name, still.archived_at) == (changed.name, archived.archived_at)
            await t.collections.set_archived(first.id, None)
            assert (await t.collections.get(first.id)).archived_at is None
            await t.collections.delete(first.id)                                  # dokümanlarıyla birlikte
            assert await t.collections.get(first.id) is None
            assert await t.documents.get(trashed.id) is None
            assert first.id not in await t.collections.ids()


async def test_collection_lookup(scope):
    async with made(scope) as m:
        mine = await m.new()
        async with scope.scope(scope.acme) as uow:
            lookup: CollectionLookup = uow.collections
            assert (await lookup.get(mine.id)).name == mine.name
            assert await lookup.get(uuid4()) is None
        async with scope.scope(scope.globex) as uow:
            assert await uow.collections.get(mine.id) is None


async def test_update_and_group_cleanup_refresh_chunk_acl(scope):
    root = f"g{uuid4().hex[:6]}"
    async with made(scope) as m:
        c = await m.new(groups=(root,))
        doc = await m.document(c, sections=("gizli madde",), acl=(root,))
        async with tables(scope, scope.acme) as t:
            assert await t.documents.sections(doc.id, ("hukuk",), 10) == []
            await t.collections.update(c.id, c.name, None, ("hukuk",))
            assert [s.content for s in await t.documents.sections(doc.id, ("hukuk",), 10)] == ["gizli madde"]
            assert await t.documents.sections(doc.id, (root,), 10) == []
            await t.collections.update(c.id, c.name, None, (f"{root}/alt",))
            assert await t.group_refs.remove(root) == 1                          # kullanır boşaldı: herkese açık
            assert [s.content for s in await t.documents.sections(doc.id, (), 10)] == ["gizli madde"]


async def test_group_references(scope):
    root, other = f"g{uuid4().hex[:6]}", f"h{uuid4().hex[:6]}"
    async with made(scope) as m:
        a = await m.new(name=f"C {root}", groups=(f"{root}/bordro",), view=(other,))
        b = await m.new(name=f"B {root}", groups=(root,))
        c = await m.new(name=f"A {root}", edit=(f"{root}/x",), delete=(f"{root}x",))   # `rootx` ağaçta değil
        async with tables(scope, scope.acme) as t:
            refs = t.group_refs
            assert refs.kind == "collection"
            assert await refs.count(root) == 3 and await refs.count(f"{root}/bordro") == 1
            assert await refs.sole_use(root) == 2                                 # c'nin kullanır listesi boş
            granted = await refs.granted((root, f"{root}/x"))
            assert [(g.kind, g.id, g.name) for g in granted] == [("collection", str(c.id), c.name),
                                                                ("collection", str(b.id), b.name)]
            assert granted[0].grants.edit == (f"{root}/x",)
        async with tables(scope, scope.globex) as t:
            assert (await t.group_refs.count(root), await t.group_refs.remove(root)) == (0, 0)
        async with tables(scope, scope.acme) as t:
            assert await t.group_refs.remove(root) == 3
            got = {x.id: x for x in await t.collections.list() if x.id in (a.id, b.id, c.id)}
            assert await t.group_refs.count(root) == 0 and await t.group_refs.granted((root,)) == []
        assert (got[a.id].allowed_groups, got[a.id].view_groups) == ((), (other,))
        assert got[b.id].allowed_groups == () and got[c.id].edit_groups == ()
        assert got[c.id].delete_groups == (f"{root}x",)


async def test_document_repository(scope):
    async with made(scope) as m:
        c = await m.new()
        d1 = uuid4()
        async with tables(scope, scope.acme) as t:
            repo: DocumentRepository = t.documents
            await repo.create(d1, c.id, "a.md", "text/markdown", "k1", 10, "1" * 64, None)
            doc = await repo.get(d1)
            assert (doc.collection_id, doc.filename, doc.mime_type, doc.object_key, doc.size_bytes, doc.sha256,
                    doc.version, doc.status, doc.chunk_count, doc.deleted_at) == (
                c.id, "a.md", "text/markdown", "k1", 10, "1" * 64, 1, DocumentStatus.PENDING, 0, None)
            assert await repo.get_by_filename(c.id, "a.md") == doc
            assert await repo.get_by_filename(c.id, "a.md", lock=True) == doc
            assert await repo.get_by_filename(c.id, "yok.md") is None
            await repo.new_version(d1, 1, "text/plain", "k2", 20, "2" * 64, None)
            v2 = await repo.get(d1)
            assert (v2.version, v2.mime_type, v2.object_key, v2.size_bytes, v2.status) == (
                2, "text/plain", "k2", 20, DocumentStatus.PENDING)
        for call in (lambda r: r.create(uuid4(), c.id, "a.md", "text/markdown", "k", 1, "3" * 64, None),
                     lambda r: r.new_version(d1, 1, "text/plain", "k3", 1, "4" * 64, None)):
            with pytest.raises(AppError) as e:
                async with tables(scope, scope.acme) as t:
                    await call(t.documents)
            assert code(e) == ("document_conflict", 409)

        d2 = await m.document(c, sections=("bir", "iki", "üç"))
        d3 = await m.document(c, sections=("gizli",), acl=("hukuk",))
        async with tables(scope, scope.acme) as t:
            repo = t.documents
            assert [d.id for d in await repo.list(c.id)] == [d1, d2.id, d3.id] and await repo.count_in_collection(c.id) == 3
            rows = await repo.sections(d2.id, None, 2)
            assert [(r.heading_path, r.page_from, r.page_to, r.content) for r in rows] == [
                (("Madde 1",), 1, 1, "bir"), (("Madde 2",), 2, 2, "iki")]
            assert await repo.sections(d3.id, ("ik",), 10) == []
            assert [r.content for r in await repo.sections(d3.id, ("hukuk",), 10)] == ["gizli"]
            assert [r.content for r in await repo.sections(d3.id, None, 10)] == ["gizli"]
            await repo.soft_delete(d2.id, "kc-acme")
        async with tables(scope, scope.acme) as t:
            await t.documents.soft_delete(d3.id, "kc-acme")
            await t.documents.soft_delete(d3.id, "kc-acme")                     # tekrar: sessizce
        async with tables(scope, scope.acme) as t:
            repo = t.documents
            assert [d.id for d in await repo.list(c.id)] == [d1] and await repo.count_in_collection(c.id) == 1
            assert [d.id for d in await repo.trash(c.id)] == [d3.id, d2.id]      # en yeni silinen önce
            assert (await repo.get(d2.id)).deleted_at is not None
            assert await repo.sections(d2.id, None, 10) == []
            assert (await repo.get_by_filename(c.id, d2.filename)).id == d2.id   # Silinenler'deki de adı tutar

        async with tables(scope, scope.globex) as t:                             # başka kurum
            repo = t.documents
            assert await repo.get(d1) is None and await repo.list(c.id) == [] and await repo.trash(c.id) == []
            assert await repo.get_by_filename(c.id, "a.md") is None and await repo.count_in_collection(c.id) == 0
            assert await repo.sections(d3.id, None, 10) == []
            await repo.restore(d2.id)
            await repo.delete(d1)
        async with tables(scope, scope.acme) as t:
            repo = t.documents
            assert (await repo.get(d2.id)).deleted_at is not None and await repo.get(d1) is not None
            await repo.restore(d2.id)
            await repo.restore(d2.id)                                            # tekrar: sessizce
            assert (await repo.get(d2.id)).deleted_at is None
            assert [r.content for r in await repo.sections(d2.id, None, 10)] == ["bir", "iki", "üç"]
            assert [d.id for d in await repo.trash(c.id)] == [d3.id]
            await repo.delete(d3.id)
            assert await repo.get(d3.id) is None and await repo.trash(c.id) == []
            assert await repo.sections(d3.id, None, 10) == []
