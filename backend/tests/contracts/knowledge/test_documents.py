"""knowledge servis sözleşmesi `Documents`: yükleme ve doküman yaşam döngüsü (ANAYASA §9 sözleşme testi; DZ3 A1).
Gerçek servis (`DocumentsService`) iki bileşimle aynı testten geçer: sahte (`FakeWorld` kapsamı, `FakeObjectStore`,
`FakeIngestQueue`, `FakeRateLimiter`) ve gerçek (`PgTenantScope` + Postgres; iş gerçek DBOS istemcisiyle doküman
satırıyla aynı işlemde kuyruğa girer, sıradaki yer `DbosIngestQueue` ile DBOS tablolarından okunur — işçi yok, iş
bekler; ham dosya gerçek RustFS'e `S3ObjectStore`; hız sınırı gerçek Redis'te `RedisRateLimiter`).

Kullanıcı tarafı — portal (doküman ekranı) ve genel RAG API'si şuna dayanır:
- yükleme `düzenler` kademesiyle (yoksa 403; kullanamadığı ya da başka kurumun koleksiyonu 404), arşivdeki
  koleksiyona `collection_archived` 409; tür uzantı + içerikle (`unsupported_document_type` 415), boyut kurumun
  `document_max_bytes`'ıyla (`document_too_large` 413; tavan `upload_ceiling`), Silinenler'de aynı ad
  `document_in_trash` 409, saatlik sınır `rate_limited` 429;
- yeni ad → sürüm 1 `pending`, ham dosya `t/<kurum>/c/<koleksiyon>/d/<doküman>/v<n>` anahtarında (dosya adı
  anahtarda yok), indeksleme işi kuyrukta; aynı ad aynı içerik → `unchanged` (yeni iş yok); aynı ad yeni içerik →
  aynı doküman yeni sürüm (`replaced`); Idempotency-Key başka içerikle `idempotency_key_reused` 422;
- liste `görür` kademesiyle; bekleyen dokümanların kuyruktaki yeri yükleme sırasıyla artar;
- içerik `görür` kademesiyle: etkin parçalar sırayla, en çok `view_max_sections` (`truncated`); Silinenler'deki 404;
- silme varsayılan Silinenler'e (`düzenler`, tekrarı sessiz), Silinenler listesi bekleme süresiyle; geri alma
  `düzenler`; `purge` yalnızca `knowledge.collections.delete` (403) — doküman ve ham dosyası hemen gider.
"""
from __future__ import annotations

import io
from types import SimpleNamespace
from uuid import uuid4

import pytest

from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from hisar_core import durable
from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from hisar_core.ratelimit import RedisRateLimiter
from modules.knowledge.adapters.dbos_ingest_queue import DbosIngestQueue
from modules.knowledge.adapters.s3_raw import S3ObjectStore
from modules.knowledge.contract import Documents, DocumentStatus
from modules.knowledge.services.documents_service import DocumentsService
from tests.contracts.conftest import Side, fake_side, pg_scope
from tests.contracts.knowledge.fakes import FakeIngestQueue, FakeObjectStore
from tests.contracts.knowledge.support import code, made
from tests.contracts.platform.fakes import FakeRateLimiter

VIEW_MAX = 2


@pytest.fixture(params=["sahte", "postgres"])
def docs(request):
    """→ (yan, servis, ham dosyayı okuyan, hız sınırı sayacı)."""
    if request.param == "sahte":
        side, store, limiter = fake_side(), FakeObjectStore(), FakeRateLimiter()
        svc = DocumentsService(side.scope, store, FakeIngestQueue(side.world), limiter, VIEW_MAX)

        async def read(key):
            return store.objects.get(key)
        yield SimpleNamespace(side=side, svc=svc, read=read, limiter=limiter)
        return
    tenants = request.getfixturevalue("tenants")
    client = durable.make_client(request.getfixturevalue("urls")["app"], instances=WORKFLOW_CLASSES)
    pg, sessions = pg_scope(request.getfixturevalue("app_engine"), client)
    side = Side("postgres", pg, tenants["acme"]["tenant"], tenants["globex"]["tenant"], sessions=sessions,
                collection=tenants["acme"]["collection"])
    bucket = request.getfixturevalue("fresh_bucket")
    limiter = RedisRateLimiter(request.getfixturevalue("redis"), f"sozlesme-{uuid4().hex[:8]}:")
    svc = DocumentsService(pg, S3ObjectStore(bucket), DbosIngestQueue(client), limiter, VIEW_MAX)
    try:
        yield SimpleNamespace(side=side, svc=svc, read=bucket.get, limiter=limiter)
    finally:
        client.destroy()


def member(side, *groups):
    return side.actor(role=Role.MEMBER, subject="kc-uye", groups=groups)


async def _up(svc, actor, collection_id, name, data, key=None, size=None):
    return await svc.upload(actor, collection_id, name, io.BytesIO(data), len(data) if size is None else size, key)


async def _fails(call, expected):
    with pytest.raises(AppError) as e:
        await call
    assert code(e) == expected


async def test_upload_versions_and_queue(docs):
    side, svc = docs.side, docs.svc
    s: Documents = svc
    owner, editor = side.actor(), member(side, "editor")
    async with made(side) as m:
        c = await m.new(edit=("editor",))
        assert await s.upload_ceiling(owner) == 52428800
        first = await _up(s, editor, c.id, "../yol/İzin  Politikası.md", b"# Izin\n\nYillik izin 14 gun.\n")
        d = first.document
        assert (first.replaced, first.unchanged, d.filename, d.status, d.version, d.mime_type) == (
            False, False, "İzin  Politikası.md", DocumentStatus.PENDING, 1, "text/markdown")
        assert d.object_key == f"t/{side.acme}/c/{c.id}/d/{d.id}/v1"
        assert await docs.read(d.object_key) == b"# Izin\n\nYillik izin 14 gun.\n"
        second = (await _up(s, owner, c.id, "ek.txt", b"ek metin")).document

        listed = {x.document.id: x.queue_position for x in await s.list(editor, c.id)}
        assert set(listed) == {d.id, second.id} and 1 <= listed[d.id] < listed[second.id]

        same = await _up(s, owner, c.id, "İzin  Politikası.md", b"# Izin\n\nYillik izin 14 gun.\n")
        assert (same.unchanged, same.replaced, same.document.id, same.document.version) == (True, False, d.id, 1)
        new = await _up(s, owner, c.id, "İzin  Politikası.md", b"# Izin\n\nYillik izin 15 gun.\n", key="anahtar-1")
        assert (new.replaced, new.unchanged, new.document.id, new.document.version) == (True, False, d.id, 2)
        assert await docs.read(f"t/{side.acme}/c/{c.id}/d/{d.id}/v2") == b"# Izin\n\nYillik izin 15 gun.\n"
        positions = {x.document.id: x.queue_position for x in await s.list(owner, c.id)}
        assert positions[d.id] > positions[second.id]                       # yeni sürümün işi sonda
        await _fails(_up(s, owner, c.id, "baska.md", b"baska", key="anahtar-1"), ("idempotency_key_reused", 422))


async def test_upload_rejections(docs):
    side, svc = docs.side, docs.svc
    owner = side.actor()
    async with made(side) as m:
        c, archived = await m.new(), await m.new()
        async with side.scope(side.acme) as uow:
            await uow.collections.set_archived(archived.id, "kc-acme")
        trashed = (await _up(svc, owner, c.id, "silinen.md", b"silinen")).document
        await svc.delete(owner, trashed.id)
        for call, expected in (
                (_up(svc, owner, c.id, "virus.exe", b"MZ"), ("unsupported_document_type", 415)),
                (_up(svc, owner, c.id, "sahte.pdf", b"duz metin"), ("unsupported_document_type", 415)),
                (_up(svc, owner, c.id, "/", b"x"), ("validation_error", 422)),
                (_up(svc, owner, c.id, "buyuk.md", b"x", size=52428801), ("document_too_large", 413)),
                (_up(svc, owner, c.id, "silinen.md", b"yeni icerik"), ("document_in_trash", 409)),
                (_up(svc, owner, archived.id, "a.md", b"x"), ("collection_archived", 409)),
                (_up(svc, member(side), c.id, "a.md", b"x"), ("forbidden", 403)),
                (_up(svc, side.actor(side.globex), c.id, "a.md", b"x"), ("not_found", 404)),
                (_up(svc, owner, uuid4(), "a.md", b"x"), ("not_found", 404))):
            await _fails(call, expected)
        async with side.scope(side.acme) as uow:
            per_hour = (await uow.effective_limits())[Limit.UPLOAD_PER_HOUR]
        for _ in range(per_hour):
            await docs.limiter.hit(f"upload:{side.acme}", per_hour, 3600)
        await _fails(_up(svc, owner, c.id, "fazla.md", b"fazla"), ("rate_limited", 429))
        assert (await _up(svc, side.actor(side.globex), (await m.new(side.globex)).id, "a.md", b"x")).document


async def test_content_list_and_trash(docs):
    side, svc = docs.side, docs.svc
    s: Documents = svc
    owner, viewer, editor = side.actor(), member(side, "denetim"), member(side, "editor")
    async with made(side) as m:
        c = await m.new(view=("denetim",), edit=("editor",))
        doc = await m.document(c, sections=("bir", "iki", "üç"))
        content = await s.content(viewer, doc.id)
        assert content.document.id == doc.id and content.truncated
        assert [(x.heading_path, x.content) for x in content.sections] == [(("Madde 1",), "bir"), (("Madde 2",), "iki")]
        short = await m.document(c, sections=("tek",))
        assert not (await s.content(owner, short.id)).truncated
        assert {x.document.id for x in await s.list(viewer, c.id)} == {doc.id, short.id}
        for call, expected in ((s.content(member(side), doc.id), ("forbidden", 403)),
                               (s.list(member(side), c.id), ("forbidden", 403)),
                               (s.content(side.actor(side.globex), doc.id), ("not_found", 404)),
                               (s.list(side.actor(side.globex), c.id), ("not_found", 404)),
                               (s.content(owner, uuid4()), ("not_found", 404))):
            await _fails(call, expected)

        await _fails(s.delete(viewer, doc.id), ("forbidden", 403))
        await s.delete(editor, doc.id)
        await s.delete(editor, doc.id)                                        # tekrar: sessizce
        trash, days = await s.trash(viewer, c.id)
        assert [d.id for d in trash] == [doc.id] and days == 30
        assert [x.document.id for x in await s.list(owner, c.id)] == [short.id]
        await _fails(s.content(owner, doc.id), ("not_found", 404))
        await _fails(s.restore(viewer, doc.id), ("forbidden", 403))
        await _fails(s.trash(member(side), c.id), ("forbidden", 403))
        restored = await s.restore(editor, doc.id)
        assert restored.deleted_at is None and (await s.restore(editor, doc.id)).id == doc.id
        assert [x.content for x in (await s.content(owner, doc.id)).sections] == ["bir", "iki"]
        assert (await s.trash(owner, c.id))[0] == []


async def test_purge(docs):
    side, svc = docs.side, docs.svc
    s: Documents = svc
    owner, editor = side.actor(), member(side, "editor")
    async with made(side) as m:
        c = await m.new(edit=("editor",))
        doc = (await _up(s, owner, c.id, "kvkk.md", b"kisisel veri")).document
        await _fails(s.delete(editor, doc.id, purge=True), ("forbidden", 403))    # modül izni yok
        await _fails(s.delete(side.actor(side.globex), doc.id, purge=True), ("not_found", 404))
        await s.delete(owner, doc.id)                                           # önce Silinenler'e, sonra imha
        await s.delete(owner, doc.id, purge=True)
        async with side.scope(side.acme) as uow:
            assert await uow.documents.get(doc.id) is None
        assert await docs.read(doc.object_key) is None
        assert (await s.trash(owner, c.id))[0] == []
        await _fails(s.delete(owner, doc.id, purge=True), ("not_found", 404))
