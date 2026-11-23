import io

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from modules.knowledge.contract import DocumentStatus
from modules.knowledge.services.collections_service import CollectionsService
from modules.knowledge.services.documents_service import DocumentsService
from tests.contracts.knowledge.fakes import FakeIngestQueue, FakeObjectStore
from tests.contracts.platform.fakes import FakeRateLimiter
from tests.portal_api.fakes import FakeWorld

PDF = b"%PDF-1.7\n" + b"x" * 100


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def store():
    return FakeObjectStore()


@pytest.fixture
def queue(world):
    return FakeIngestQueue(world)


@pytest.fixture
def svc(world, store, queue):
    return DocumentsService(world, store, queue, FakeRateLimiter())


@pytest.fixture
def acme(world):
    return world.add_tenant("acme")


def _as(tenant, role=Role.ADMIN, groups=()):
    return Principal(tenant.id, Actor.USER, "kc-a", role, tuple(groups))


@pytest.fixture
async def col(world, store, acme):
    return await CollectionsService(world).create(_as(acme), "Sözleşmeler", None, [])


async def _up(svc, acme, col, name="sozlesme.pdf", data=PDF, key=None, actor=None):
    return await svc.upload(actor or _as(acme), col.id, name, io.BytesIO(data), len(data), key)


async def test_upload_stores_object_then_row_then_enqueues(svc, store, queue, acme, col):
    r = await _up(svc, acme, col)
    d = r.document
    assert (r.replaced, r.unchanged, d.status, d.version) == (False, False, DocumentStatus.PENDING, 1)
    assert store.objects[d.object_key] == PDF and "sozlesme" not in d.object_key   # dosya adı anahtarda yok
    assert queue.jobs == [(acme.id, d.id, 1)]


async def test_same_name_new_content_is_new_version_same_content_is_unchanged(svc, queue, acme, col):
    first = (await _up(svc, acme, col)).document
    same = await _up(svc, acme, col)
    assert same.unchanged and same.document.version == 1 and len(queue.jobs) == 1
    second = await _up(svc, acme, col, data=PDF + b"degisti")
    assert second.replaced and second.document.id == first.id and second.document.version == 2
    assert queue.jobs[-1] == (acme.id, first.id, 2)


@pytest.mark.parametrize(("name", "data", "code"), [
    ("virus.exe", b"MZ", "unsupported_document_type"),
    ("sahte.pdf", b"PK\x03\x04zip", "unsupported_document_type"),
])
async def test_type_is_checked_by_content(svc, acme, col, name, data, code):
    with pytest.raises(AppError) as e:
        await _up(svc, acme, col, name=name, data=data)
    assert e.value.code == code


async def test_limits(svc, world, acme, col):
    world.document_max_bytes = 10
    with pytest.raises(AppError) as e:
        await _up(svc, acme, col)
    assert (e.value.code, e.value.status) == ("document_too_large", 413)
    world.document_max_bytes, world.documents_per_collection = 10_000, 1
    await _up(svc, acme, col, name="a.pdf")
    with pytest.raises(AppError) as e:
        await _up(svc, acme, col, name="b.pdf")
    assert e.value.code == "document_limit_reached"
    await _up(svc, acme, col, name="a.pdf", data=PDF + b"v2")       # yeni sürüm sınırı aşmaz


async def test_storage_down_leaves_no_row(svc, world, store, acme, col):
    store.fail = True
    with pytest.raises(AppError) as e:
        await _up(svc, acme, col)
    assert e.value.code == "storage_unavailable" and not world.documents


async def test_job_and_row_commit_together(svc, world, queue, acme, col):
    """İş doküman satırıyla aynı transaction'da (H17): kuyruğa yazılamazsa satır da yok, "pending'de kalan" olmaz."""
    world.jobs_fail = True
    with pytest.raises(RuntimeError):
        await _up(svc, acme, col)
    assert not world.documents and queue.jobs == []


async def test_idempotent_replay_returns_first_result(svc, store, queue, acme, col):
    a = await _up(svc, acme, col, key="istek-anahtari-1")
    b = await _up(svc, acme, col, key="istek-anahtari-1")
    assert a.document.id == b.document.id and len(queue.jobs) == 1


async def test_member_cannot_upload_or_delete(svc, acme, col):
    with pytest.raises(AppError) as e:
        await _up(svc, acme, col, actor=_as(acme, Role.MEMBER))
    assert e.value.code == "forbidden"


async def test_delete_moves_to_trash_then_restore_or_purge(svc, world, store, acme, col):
    """YT3 K12 c: silme Silinenler'e (kayıt ve ham dosya durur, geri alınır); hemen imha yalnızca sahip izniyle."""
    d = (await _up(svc, acme, col)).document
    await _up(svc, acme, col, data=PDF + b"v2")
    assert len(store.objects) == 2
    await svc.delete(_as(acme), d.id)                                   # yönetici (düzenler): Silinenler'e
    assert world.documents[d.id].deleted_at is not None and len(store.objects) == 2
    assert [x.document.id for x in await svc.list(_as(acme), col.id)] == []
    trashed, days = await svc.trash(_as(acme), col.id)
    assert [x.id for x in trashed] == [d.id] and days == 30
    with pytest.raises(AppError) as e:                                  # Silinenler'deki adla yükleme
        await _up(svc, acme, col, data=PDF + b"v3")
    assert e.value.code == "document_in_trash"
    restored = await svc.restore(_as(acme), d.id)
    assert restored.deleted_at is None and [x.document.id for x in await svc.list(_as(acme), col.id)] == [d.id]
    with pytest.raises(AppError) as e:
        await svc.delete(_as(acme), d.id, purge=True)                   # admin: modül silme izni yok
    assert (e.value.status, e.value.code) == (403, "forbidden")
    await svc.delete(_as(acme, Role.OWNER), d.id, purge=True)          # sahip: hemen imha (KVKK)
    assert d.id not in world.documents and not store.objects
    actions = [a for _, a, _, _ in world.audit]
    assert {"document.trashed", "document.restored", "document.deleted"} <= set(actions)


async def test_queue_position_only_for_pending(svc, world, acme, col):
    a = (await _up(svc, acme, col, name="a.pdf")).document
    b = (await _up(svc, acme, col, name="b.pdf")).document
    world.documents[a.id] = world.documents[a.id].__class__(**{**world.documents[a.id].__dict__,
                                                              "status": DocumentStatus.READY})
    listed = {i.document.id: i.queue_position for i in await svc.list(_as(acme), col.id)}
    assert listed == {a.id: None, b.id: 2}


async def test_cross_tenant_upload_and_delete_are_404(svc, world, acme, col):
    other = world.add_tenant("baska")
    with pytest.raises(AppError) as e:
        await _up(svc, other, col, actor=_as(other))
    assert e.value.code == "not_found"
    d = (await _up(svc, acme, col)).document
    with pytest.raises(AppError) as e:
        await svc.delete(_as(other), d.id)
    assert e.value.code == "not_found" and d.id in world.documents


async def test_zip_bomb_is_rejected_at_upload(svc, acme, col):
    """Güvenlik incelemesi 2026-10: 1,5 MB docx işçide 4 GB açıyordu. Merkez dizinden, açmadan reddedilir."""
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", b"0" * (2 << 20))          # sınır testte 1 MB
    with pytest.raises(AppError) as e:
        await _up(svc, acme, col, name="bomba.docx", data=buf.getvalue())
    assert (e.value.code, e.value.status) == ("archive_too_large", 413)
