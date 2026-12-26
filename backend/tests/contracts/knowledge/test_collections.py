"""knowledge servis sözleşmeleri: `Collections` ve koleksiyon arşivi `CollectionArchiving` (ANAYASA §9 sözleşme testi;
DZ3 A1). Gerçek servisler (`CollectionsService`, `CollectionArchive`; bağlı asistanlar portal bileşiminin
`StudioCollectionUsage`'ıyla studio deposundan) sahte kapsamla (`FakeCollections`, `FakeDocuments`, `FakeObjectStore`)
ve gerçek bileşimle (`PgTenantScope` + Postgres, olaylar kaydedici DBOS istemcisiyle; ham dosyalar gerçek RustFS'e
`S3ObjectStore`) aynı testten geçer. Dört göz önerisi (kurumda onay kuralı açıkken kademeyle silme) platform
`Approvals` sözleşmesinin konusu; burada kural kapalı yol ve onaylanmış istekle silme (karar aynı
işlemde, CY2 K6) sınanır.

Kullanıcı tarafı — portal (koleksiyon ekranı, arşiv / kalıcı silme) ve genel RAG API'si şuna dayanır:
- liste ve okuma kademeyle: kullanamadığı koleksiyon yokmuş gibi (404), arşivdekini yalnızca `görür` ve üstü görür;
  başka kurumun koleksiyonu 404;
- oluşturma modül izniyle (yoksa `forbidden` 403); ad temizlenir, boş ad `validation_error` 422, aynı ad
  `collection_name_taken` 409, kurum sınırında `collection_limit_reached` 409;
- güncelleme `düzenler` kademesiyle; kademe grupları ve genel API yalnızca modül izniyle ve yalnızca değişiyorsa
  (`forbidden` 403, `access`/`module_permission`); açıklama yalnızca `description_set` ile değişir;
- arşiv etkisi: bağlı asistanlar (ada göre), doküman / alım süren / Silinenler sayısı; arşiv ve arşivden çıkarma
  `düzenler`, tekrarı sessiz, alım süren doküman varken `collection_busy` 409;
- kalıcı silme yalnızca arşivden (`collection_not_archived` 409), alım süren varken `collection_delete_blocked` 409;
  modül izni ya da `siler` kademesiyle (yoksa 403); dokümanlar aynı işlemde gider, `knowledge.collection_deleted`
  tüketicileri (studio, conversations) aynı işlemde kuyruğa girer, koleksiyonun ham dosyaları silinir (başka
  koleksiyonunkiler kalır).
"""
from __future__ import annotations

import io
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from apps.shared.adapters.studio_collection_usage import StudioCollectionUsage
from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.conversations.contract import ON_COLLECTION_DELETED as CONVERSATIONS_ON_COLLECTION_DELETED
from modules.knowledge.adapters.s3_raw import S3ObjectStore
from modules.knowledge.contract import CollectionArchiving, Collections, DocumentStatus, LevelGroups
from modules.knowledge.domain.documents.keys import collection_prefix, object_key
from modules.knowledge.services.collection_archive import CollectionArchive, _fingerprint
from modules.knowledge.services.collections_service import CollectionsService
from modules.platform.contract import ChangeKind, ChangeStatus, Proposal
from modules.studio.contract import ON_COLLECTION_DELETED as STUDIO_ON_COLLECTION_DELETED
from tests.contracts.conftest import pg_side
from tests.contracts.knowledge.fakes import FakeObjectStore
from tests.contracts.knowledge.support import code, made
from tests.contracts.studio.support import made as made_assistants


@pytest.fixture
def store(scope, request):
    """Ham dosyalar: sahte tarafta bellek içi, Postgres tarafında gerçek RustFS (teste özel kova)."""
    return FakeObjectStore() if scope.fake else S3ObjectStore(request.getfixturevalue("fresh_bucket"))


def member(side, *groups, subject="kc-uye"):
    return side.actor(role=Role.MEMBER, subject=subject, groups=groups)


def ids(collections) -> set:
    return {c.id for c in collections}


async def _fails(call, expected):
    with pytest.raises(AppError) as e:
        await call
    assert code(e) == expected
    return e.value


async def test_create_list_get(scope):
    svc: Collections = CollectionsService(scope.scope)
    owner, other = scope.actor(), scope.actor(scope.globex)
    async with made(scope) as m:
        name = f"Sözleşme {uuid4().hex[:8]}"
        open_ = await svc.create(owner, f"  {name}   açık ", "  ", [], api_access=True,
                                 levels=LevelGroups(view=["denetim"], edit=["editor"], delete=["silici"]))
        m.track(scope.acme, open_.id)
        assert (open_.name, open_.description, open_.allowed_groups, open_.view_groups, open_.edit_groups,
                open_.delete_groups, open_.api_access) == (f"{name} açık", None, (), ("denetim",), ("editor",),
                                                           ("silici",), True)
        ik = await svc.create(owner, f"{name} ik", "İK belgeleri", ["ik"])
        m.track(scope.acme, ik.id)
        archived = await m.new()
        async with scope.scope(scope.acme) as uow:
            await uow.collections.set_archived(archived.id, "kc-acme")

        for call, expected in ((svc.create(owner, "   ", None, []), ("validation_error", 422)),
                               (svc.create(owner, f"{name} ik", None, []), ("collection_name_taken", 409)),
                               (svc.create(member(scope), "Üye", None, []), ("forbidden", 403))):
            await _fails(call, expected)

        assert {open_.id, ik.id, archived.id} <= ids(await svc.list(owner))
        seen = ids(await svc.list(member(scope)))
        assert open_.id in seen and ik.id not in seen and archived.id not in seen      # arşivdeki: kullanır görmez
        assert ik.id in ids(await svc.list(member(scope, "ik")))
        assert not ids(await svc.list(other)) & {open_.id, ik.id, archived.id}

        assert (await svc.get(member(scope, "ik"), ik.id)).description == "İK belgeleri"
        assert (await svc.get(owner, archived.id)).archived_at is not None
        assert (await svc.get(member(scope, "denetim"), open_.id)).id == open_.id
        for actor, cid in ((member(scope), ik.id), (member(scope), archived.id), (other, ik.id), (owner, uuid4())):
            await _fails(svc.get(actor, cid), ("not_found", 404))


async def test_create_respects_tenant_limit(scope):
    svc: Collections = CollectionsService(scope.scope)
    owner = scope.actor()
    async with made(scope) as m:
        async with scope.scope(scope.acme) as uow:
            room = (await uow.effective_limits())[Limit.COLLECTIONS_PER_TENANT] - await uow.collections.count()
        for _ in range(room):
            m.track(scope.acme, (await svc.create(owner, f"Dolu {uuid4().hex[:8]}", None, [])).id)
        await _fails(svc.create(owner, f"Taşan {uuid4().hex[:8]}", None, []), ("collection_limit_reached", 409))


async def test_update(scope):
    svc: Collections = CollectionsService(scope.scope)
    owner, editor = scope.actor(), member(scope, "editor")
    async with made(scope) as m:
        c = await m.new(groups=("ik",), edit=("editor",))
        renamed = await svc.update(editor, c.id, f"  {c.name} yeni ", "açıklama", ["ik"], description_set=True,
                                   levels=LevelGroups(edit=["editor"]))             # aynı değer: modül izni gerekmez
        assert (renamed.name, renamed.description, renamed.allowed_groups) == (f"{c.name} yeni", "açıklama", ("ik",))
        kept = await svc.update(editor, c.id, None, None, None, description_set=False)
        assert (kept.name, kept.description) == (renamed.name, "açıklama")
        err = await _fails(svc.update(editor, c.id, None, None, ["ik", "hukuk"], description_set=False),
                           ("forbidden", 403))
        assert err.details == [{"field": "access", "issue": "module_permission"}]
        await _fails(svc.update(editor, c.id, None, None, None, description_set=False, api_access=True),
                     ("forbidden", 403))
        changed = await svc.update(owner, c.id, None, None, ["hukuk"], description_set=True, api_access=True,
                                   levels=LevelGroups(view=["denetim"]))
        assert (changed.description, changed.allowed_groups, changed.view_groups, changed.edit_groups,
                changed.api_access) == (None, ("hukuk",), ("denetim",), ("editor",), True)
        other = await m.new()
        await _fails(svc.update(owner, c.id, other.name, None, None, description_set=False),
                     ("collection_name_taken", 409))
        await _fails(svc.update(member(scope, "denetim"), c.id, "Görür", None, None, description_set=False),
                     ("forbidden", 403))
        await _fails(svc.update(scope.actor(scope.globex), c.id, "Ele", None, None, description_set=False),
                     ("not_found", 404))
        await _fails(svc.update(member(scope), c.id, "Ele", None, None, description_set=False), ("not_found", 404))


async def test_archive_impact_and_unarchive(scope, store):
    svc: CollectionArchiving = CollectionArchive(scope.scope, store, StudioCollectionUsage(scope.scope))
    owner, editor = scope.actor(), member(scope, "editor")
    async with made_assistants(scope) as assistants, made(scope) as m:
        c = await m.new(edit=("editor",))
        await m.document(c)
        await m.document(c, status=DocumentStatus.FAILED)
        trashed = await m.document(c)
        bound = await assistants.new(name=f"Bağlı {uuid4().hex[:6]}")
        async with scope.scope(scope.acme) as uow:
            await uow.documents.soft_delete(trashed.id, "kc-acme")
            await uow.assistants.set_collections(bound.id, [c.id])
        impact = await svc.impact(editor, c.id)
        assert (impact.assistants, impact.documents, impact.busy_documents, impact.trashed_documents,
                impact.searches_30d) == ((bound.name,), 2, 0, 1, None)

        await svc.archive(editor, c.id)
        await svc.archive(editor, c.id)                                         # tekrar: sessizce
        async with scope.scope(scope.acme) as uow:
            assert (await uow.collections.get(c.id)).archived_at is not None
        await svc.unarchive(editor, c.id)
        await svc.unarchive(editor, c.id)
        async with scope.scope(scope.acme) as uow:
            assert (await uow.collections.get(c.id)).archived_at is None

        busy = await m.new()
        await m.document(busy, status=DocumentStatus.PENDING)
        await m.document(busy, status=DocumentStatus.PROCESSING)
        assert (await svc.impact(owner, busy.id)).busy_documents == 2
        err = await _fails(svc.archive(owner, busy.id), ("collection_busy", 409))
        assert err.details == [{"field": "busy_documents", "issue": "2"}]
        for call, expected in ((svc.archive(member(scope), c.id), ("forbidden", 403)),
                               (svc.impact(member(scope), c.id), ("forbidden", 403)),
                               (svc.unarchive(member(scope), c.id), ("forbidden", 403)),
                               (svc.archive(scope.actor(scope.globex), c.id), ("not_found", 404)),
                               (svc.impact(scope.actor(scope.globex), c.id), ("not_found", 404))):
            await _fails(call, expected)


async def test_delete(scope, store):
    svc: CollectionArchiving = CollectionArchive(scope.scope, store, StudioCollectionUsage(scope.scope))
    owner, deleter = scope.actor(), member(scope, "silici")
    async with made(scope) as m:
        c, kept = await m.new(delete=("silici",)), await m.new()
        doc = await m.document(c)
        for coll, did in ((c, doc.id), (kept, uuid4())):
            key = object_key(scope.acme, coll.id, did, 1)
            await store.put(key, io.BytesIO(b"ham"), 3, "text/plain")
        await _fails(svc.delete(owner, c.id), ("collection_not_archived", 409))
        async with scope.scope(scope.acme) as uow:
            await uow.collections.set_archived(c.id, "kc-acme")
        await _fails(svc.delete(member(scope), c.id), ("forbidden", 403))         # `siler` kademesi yok
        await _fails(svc.delete(scope.actor(scope.globex), c.id), ("not_found", 404))
        pending = await m.document(c, status=DocumentStatus.PENDING)
        await _fails(svc.delete(owner, c.id), ("collection_delete_blocked", 409))
        async with scope.scope(scope.acme) as uow:
            await uow.documents.delete(pending.id)

        await svc.delete(deleter, c.id)                                          # kaynak kademesiyle (kural kapalı)
        async with scope.scope(scope.acme) as uow:
            assert await uow.collections.get(c.id) is None and await uow.documents.get(doc.id) is None
        for workflow in (STUDIO_ON_COLLECTION_DELETED, CONVERSATIONS_ON_COLLECTION_DELETED):
            assert (str(scope.acme), str(c.id)) in scope.queued(workflow)
        assert await store.delete_prefix(collection_prefix(scope.acme, c.id)) == 0      # ham dosyalar gitti
        assert await store.delete_prefix(collection_prefix(scope.acme, kept.id)) == 1   # öteki koleksiyonunki kaldı

        await _fails(svc.delete(owner, c.id), ("not_found", 404))
        async with scope.scope(scope.acme) as uow:
            await uow.collections.set_archived(kept.id, "kc-acme")
        await svc.delete(owner, kept.id)                                         # modül izniyle
        async with scope.scope(scope.acme) as uow:
            assert await uow.collections.get(kept.id) is None


async def _delete_request(side, m, store):
    """Arşivdeki koleksiyon, ham dosyası ve `kc-isteyen`in bekleyen kalıcı silme isteği."""
    c = await m.new()
    doc = await m.document(c)
    await store.put(object_key(side.acme, c.id, doc.id, 1), io.BytesIO(b"ham"), 3, "text/plain")
    async with side.scope(side.acme) as uow:
        await uow.collections.set_archived(c.id, "kc-acme")
        archived = await uow.collections.get(c.id)
        pending = await uow.approvals.propose("kc-isteyen", Proposal(
            ChangeKind.RESOURCE_DELETE, str(c.id), c.name, {"resource": "collection", "id": str(c.id)},
            _fingerprint(archived)))
    return c.id, doc.id, pending.request


async def _untouched(side, store, collection_id, document_id, request_id) -> str:
    """Koleksiyon, dokümanı ve ham dosyası yerinde; isteğin durumunu döner."""
    async with side.scope(side.acme) as uow:
        assert await uow.collections.get(collection_id) and await uow.documents.get(document_id)
        request = await uow.approvals.get(request_id)
    assert await store.delete_prefix(collection_prefix(side.acme, collection_id)) == 1
    return request.status


async def test_approved_delete_writes_the_decision_itself(scope, store):
    svc: CollectionArchiving = CollectionArchive(scope.scope, store, StudioCollectionUsage(scope.scope))
    async with made(scope) as m:
        cid, _, request = await _delete_request(scope, m, store)
        await svc.delete(scope.actor(), cid, approved=request)
        async with scope.scope(scope.acme) as uow:
            decided = await uow.approvals.get(request.id)
            assert await uow.collections.get(cid) is None
        assert (decided.status, decided.decided_by) == (ChangeStatus.APPROVED, "kc-acme")


async def test_rejected_request_deletes_nothing(scope, store):
    """Onaylayan isteği okuduktan sonra başkası reddetti: elde bekleyen hâli var, silme uygulanmaz (G8)."""
    svc: CollectionArchiving = CollectionArchive(scope.scope, store, StudioCollectionUsage(scope.scope))
    async with made(scope) as m:
        cid, did, request = await _delete_request(scope, m, store)
        async with scope.scope(scope.acme) as uow:
            await uow.approvals.decide(request.id, ChangeStatus.REJECTED, "kc-baska", "olmaz")
        await _fails(svc.delete(scope.actor(), cid, approved=request), ("change_request_closed", 409))
        assert await _untouched(scope, store, cid, did, request.id) == ChangeStatus.REJECTED


async def test_failed_decision_deletes_nothing(request):
    """Karar satırı yazılamadı (veritabanının dört göz kısıtı: isteyen karar veremez): silme de yok."""
    side, store = pg_side(request), FakeObjectStore()
    svc: CollectionArchiving = CollectionArchive(side.scope, store, StudioCollectionUsage(side.scope))
    async with made(side) as m:
        cid, did, cr = await _delete_request(side, m, store)
        with pytest.raises(IntegrityError):
            await svc.delete(side.actor(subject="kc-isteyen"), cid, approved=cr)
        assert await _untouched(side, store, cid, did, cr.id) == ChangeStatus.PENDING


async def test_failed_delete_leaves_the_request_pending(request, monkeypatch):
    """Silme olayı kuyruğa giremedi: karar da geri alınır, istek yeniden onaylanabilir."""
    side, store = pg_side(request), FakeObjectStore()
    svc: CollectionArchiving = CollectionArchive(side.scope, store, StudioCollectionUsage(side.scope))
    async with made(side) as m:
        cid, did, cr = await _delete_request(side, m, store)

        def down(sync_conn, options, *args):
            if options["workflow_name"] == STUDIO_ON_COLLECTION_DELETED:
                raise ConnectionError("kuyruk yok")
        monkeypatch.setattr(side.dbos, "enqueue_in_transaction", down)
        with pytest.raises(ConnectionError):
            await svc.delete(side.actor(), cid, approved=cr)
        assert await _untouched(side, store, cid, did, cr.id) == ChangeStatus.PENDING
