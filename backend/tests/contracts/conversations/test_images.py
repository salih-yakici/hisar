"""conversations sohbet resmi (GR adım 6, K4–K8; ANAYASA §9 sözleşme testi): gerçek `AttachmentService` ve
`ConversationService` iki bileşimle aynı testten geçer:
- sahte: `FakeWorld` kapsamı (`FakeAttachments`), `FakeImageStore`;
- gerçek: `PgTenantScope` (Postgres + RLS, `conversation_attachments.image_key`), resim gerçek nesne deposunda
  (`S3ImageStore` / `S3ImageReader` → RustFS).

Kullanıcı tarafı — portalın ek ucu, sohbet gönderimi, harness'in resim okuyucusu ve silme yolları şuna dayanır:
- PNG / JPEG / WebP yüklemede temizlenir (EXIF / konum yok, uzun kenar `max_side`'a, meta verisiz WebP) ve
  `images/<kurum>/<kişi özeti>/<ek>` anahtarında saklanır; satırda metin yok (`chars` 0), `image` true;
- sıra ve kodlar: kurum kapalı 403 `image_input_not_allowed`, görme modeli yok 422 `image_input_unsupported`, depo
  sırrı yok 503 `image_store_disabled`, uzantı / imza uyuşmazlığı ve izinsiz biçim 415, bozuk resim 422
  `parse_failed`, büyük dosya 413; depo yanıt vermezse 502 `storage_unavailable` ve satır yazılmaz;
- gönderimde modele ad + başvuru + bu iletiyle mi; kurum sonradan kapanırsa yeni resim 403, eski resim yalnızca adıyla;
- okuyucu yalnızca kurumun biçimli anahtarını depoya sorar; başka kurumun eki 404, başka kurumun satırı görünmez (RLS);
- gönderilmemiş resim silinince, konuşma (tekil / toplu) silinince nesne de gider; başkasının konuşmasındaki kalır.
"""
from __future__ import annotations

import io
from types import SimpleNamespace
from uuid import uuid4

import pytest
from PIL import Image

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.images import BoundedImageCleaner
from hisar_core.limits import Limit
from hisar_core.ratelimit import RedisRateLimiter
from modules.conversations.adapters.s3_images import S3ImageReader, S3ImageStore
from modules.conversations.contract import GENERAL, ImageReader, owned_by, person_images_prefix
from modules.conversations.services.attachments import AttachmentService
from modules.conversations.services.chat import ChatService
from modules.conversations.services.conversations import ConversationService
from modules.conversations.services.image_input_settings import ImageInputSettingsService
from modules.conversations.services.image_upload import ImageIntake
from modules.knowledge.adapters.parsing_document_reader import ParsingDocumentReader
from modules.platform.adapters.call_keys import CallKeysAdapter
from tests.contracts.conversations.fakes import (
    FakeAssistantGateway,
    FakeImageStore,
    FakeModelGateway,
    FakeStorageMasker,
)
from tests.contracts.conversations.support import fails, made, make_side, set_team, sql, user_id
from tests.contracts.knowledge.fakes import FakeDocumentReader
from tests.contracts.platform.fakes import FakeApiKeyGateway, FakeChatKeyStore, FakeRateLimiter

SIDE = 64                                     # testin görme kenarı (üretimde katalogdan)
KEY = Limit.IMAGE_INPUT_ALLOWED
GPS_TAG = 0x8825


def _photo(size=(200, 100), fmt="JPEG") -> bytes:
    """Konum (GPS) ve EXIF taşıyan fotoğraf."""
    img = Image.new("RGB", size, (200, 30, 30))
    exif = Image.Exif()
    exif[0x010F] = "Kamera Markası"
    exif[GPS_TAG] = {1: "N", 2: (41.0, 2.0, 3.0)}
    out = io.BytesIO()
    img.save(out, fmt, exif=exif)
    return out.getvalue()


def _png(size=(10, 10)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size).save(out, "PNG")
    return out.getvalue()


class Unreachable:
    """Depo yanıt vermez (her çağrı storage_unavailable)."""

    def __getattr__(self, name):
        async def fail(*args, **kwargs):
            raise AppError("storage_unavailable", 502, "Depolama hatası: deneme")
        return fail


@pytest.fixture(params=["sahte", "postgres"])
def parts(request):
    """→ (yan, depo, okuyucu, depodaki bayt okuyucu, hız sınırı, belge okuyucu)."""
    side = make_side(request)
    if side.fake:
        store = FakeImageStore()

        async def stored(key):
            found = store.objects_by_key.get(key)
            return found[0] if found else None
        return SimpleNamespace(side=side, store=store, reader=store, stored=stored, limiter=FakeRateLimiter(),
                               doc_reader=FakeDocumentReader())
    bucket = request.getfixturevalue("fresh_bucket")
    return SimpleNamespace(side=side, store=S3ImageStore(bucket), reader=S3ImageReader(bucket), stored=bucket.get,
                           limiter=RedisRateLimiter(request.getfixturevalue("redis"), f"sozlesme-{uuid4().hex[:8]}:"),
                           doc_reader=ParsingDocumentReader())


@pytest.fixture
async def images(parts):
    side, store = parts.side, parts.store
    await _forget(side)
    gw = FakeAssistantGateway(FakeApiKeyGateway())
    keys = CallKeysAdapter(gw._gateway, FakeChatKeyStore(), FakeRateLimiter())
    cleaner = BoundedImageCleaner(concurrency=2, timeout_s=30)

    def uploads(store_=store, side_=SIDE):
        return AttachmentService(side.scope, parts.limiter, parts.doc_reader, None,
                                 ImageIntake(store_, cleaner, side_))

    reader: ImageReader = parts.reader
    before = await set_team(side, "team-acme")
    try:
        yield SimpleNamespace(
            side=side, store=store, reader=reader, stored=parts.stored, gw=gw, uploads=uploads, svc=uploads(),
            chat=ConversationService(side.scope, ChatService(side.scope, keys, gw, FakeModelGateway(gw)),
                                     FakeStorageMasker(), store))
    finally:
        await set_team(side, before)
        await _forget(side)


async def _forget(side) -> None:
    if not side.fake:
        await sql(side, side.acme, "DELETE FROM limits WHERE tenant_id = :t AND key = :k", k=KEY.value)


async def _switch(side, *, allowed: bool) -> None:
    await ImageInputSettingsService(side.scope).set(side.actor(role=Role.OWNER, subject="kc-acme"), allowed=allowed,
                                                    reason=None)


def _up(svc, actor, name, data, size=None):
    return svc.upload(actor, name, io.BytesIO(data), len(data) if size is None else size)


async def test_upload_cleans_and_stores_under_tenant_and_person(images):
    side, svc = images.side, images.svc
    async with made(side) as m:
        owner = await m.person(role=Role.MEMBER)
        att = await _up(svc, owner, "../yol/Fotoğraf.JPG", _photo())
        assert (att.filename, att.doc_type, att.chars, att.content, att.image, att.raw_key) == (
            "Fotoğraf.JPG", "image", 0, "", True, None)
        assert owned_by(side.acme, att.image_key) and att.image_key.startswith(
            person_images_prefix(side.acme, owner.subject)) and att.image_key.endswith(str(att.id))
        data = await images.stored(att.image_key)
        with Image.open(io.BytesIO(data)) as img:
            assert img.format == "WEBP" and max(img.size) == SIDE and not img.getexif()
            assert "exif" not in img.info and "icc_profile" not in img.info and "xmp" not in img.info
        assert await images.reader.read(side.acme, att.image_key) == data
        assert await images.reader.read(side.globex, att.image_key) is None          # başka kurumun anahtarı
        async with side.scope(side.acme) as uow:
            (pending,) = await uow.attachments.pending(await user_id(uow, owner), [att.id])
        assert pending.image_key == att.image_key and pending.image is True
        sandbox = await images.svc.upload_for_sandbox(owner, "a.png", io.BytesIO(_png()), len(_png()))
        assert sandbox.image and sandbox.raw_key is None                              # resim sandbox'a girmez


async def test_upload_errors_in_order(images):
    side, svc = images.side, images.svc
    async with side.scope(side.acme) as uow:
        max_bytes = (await uow.effective_limits())[Limit.CHAT_ATTACHMENT_MAX_BYTES]
    async with made(side) as m:
        owner = await m.person()
        for call, expected in (
                (_up(svc, side.actor(subject="kc-yok"), "a.png", _png()), ("forbidden", 403)),
                (_up(svc, owner, "a.png", _png(), size=max_bytes + 1), ("document_too_large", 413)),
                (_up(svc, owner, "sahte.png", b"%PDF-1.7 ...."), ("unsupported_document_type", 415)),
                (_up(svc, owner, "a.gif", b"GIF89a" + b"\x00" * 20), ("unsupported_document_type", 415)),
                (_up(svc, owner, "kirik.png", _png()[:40]), ("parse_failed", 422)),
                (_up(images.uploads(side_=None), owner, "a.png", _png()), ("image_input_unsupported", 422)),
                (_up(images.uploads(store_=None), owner, "a.png", _png()), ("image_store_disabled", 503)),
                (_up(images.uploads(store_=Unreachable()), owner, "a.png", _png()),
                 ("storage_unavailable", 502))):
            await fails(call, expected)
        await _switch(side, allowed=False)
        await fails(_up(images.uploads(store_=None, side_=None), owner, "a.png", _png()),
                    ("image_input_not_allowed", 403))                                  # kurum önce
        assert (await _up(svc, owner, "not.md", b"# Not\n\nMetin.\n")).image is None   # metin eki etkilenmez
        async with side.scope(side.acme) as uow:                                       # yarım yükleme satır bırakmadı
            assert await uow.attachments.image_keys(await user_id(uow, owner)) == []


async def test_send_passes_reference_and_follows_tenant_switch(images):
    side, svc, chat, gw = images.side, images.svc, images.chat, images.gw
    async with made(side) as m:
        owner = await m.person(role=Role.MEMBER)
        first = await _up(svc, owner, "ekran.png", _png())
        note = await m.attachment(owner, "Ek metni", "not.md")
        asked = await chat.ask(owner, GENERAL, None, "Resme bak", [first.id, note.id])
        assert gw.calls[-1]["metadata"]["attachments"] == [
            {"name": "ekran.png", "image": True, "current": True, "image_key": first.image_key},
            {"name": "not.md", "text": "Ek metni"}]
        (linked, _) = await chat.attachments(owner, asked.conversation_id)
        assert linked.image is True and linked.message_seq == 0
        await chat.ask(owner, GENERAL, asked.conversation_id, "Tekrar bak")
        assert gw.calls[-1]["metadata"]["attachments"][0] == {
            "name": "ekran.png", "image": True, "current": False, "image_key": first.image_key}

        second = await _up(svc, owner, "ikinci.png", _png())
        await _switch(side, allowed=False)
        await fails(chat.ask(owner, GENERAL, asked.conversation_id, "Yenisine bak", [second.id]),
                    ("image_input_not_allowed", 403))
        await fails(chat.draft_attachments(owner, [second.id]), ("image_input_not_allowed", 403))
        await chat.ask(owner, GENERAL, asked.conversation_id, "Eskisine bak")
        assert gw.calls[-1]["metadata"]["attachments"][0] == {"name": "ekran.png", "image": True, "current": False}
        await _switch(side, allowed=True)
        assert await chat.draft_attachments(owner, [second.id]) == [
            {"name": "ikinci.png", "image": True, "current": True, "image_key": second.image_key}]


async def test_deleting_removes_objects_only_of_that_person(images):
    side, svc, chat = images.side, images.svc, images.chat
    async with made(side) as m:
        owner, someone, other = await m.person(), await m.person(), await m.person(side.globex)
        pending = await _up(svc, owner, "a.png", _png())
        await fails(svc.delete(someone, pending.id), ("not_found", 404))
        await fails(svc.delete(other, pending.id), ("not_found", 404))
        await svc.delete(owner, pending.id)
        assert await images.stored(pending.image_key) is None

        sent = [await _up(svc, owner, f"{n}.png", _png()) for n in ("bir", "iki", "uc")]
        theirs = await _up(svc, someone, "onun.png", _png())
        one = await chat.ask(owner, GENERAL, None, "Bak", [sent[0].id])
        two = await chat.ask(owner, GENERAL, None, "Bak", [sent[1].id, sent[2].id])
        their = await chat.ask(someone, GENERAL, None, "Bak", [theirs.id])
        await fails(chat.ask(other, GENERAL, None, "Bak", [sent[0].id]), ("not_found", 404))
        async with side.scope(side.globex) as uow:                                     # RLS / kurum süzgeci
            assert await uow.attachments.image_keys(await user_id(uow, other)) == []
        await fails(chat.delete(other, one.conversation_id), ("not_found", 404))
        await chat.delete(owner, one.conversation_id)
        assert await images.stored(sent[0].image_key) is None
        assert await images.stored(sent[1].image_key) is not None
        assert await chat.delete_all(owner) == 1
        assert [await images.stored(a.image_key) for a in sent[1:]] == [None, None]
        assert await images.stored(theirs.image_key) is not None                      # başkasınınki kalır
        await chat.delete(someone, their.conversation_id)
        assert await images.stored(theirs.image_key) is None
        assert await chat.list(owner, None) == [] and two.conversation_id


async def test_delete_survives_store_failure(images):
    """Nesne silinemezse satır yine silinir (istek başarılı); nesne yetim kalır, süpürücü toplar."""
    side, svc = images.side, images.svc
    async with made(side) as m:
        owner = await m.person()
        att = await _up(svc, owner, "a.png", _png())
        broken = ConversationService(side.scope, images.chat._chat, None, Unreachable())
        sent = await images.chat.ask(owner, GENERAL, None, "Bak", [att.id])
        await broken.delete(owner, sent.conversation_id)
        await fails(images.chat.get(owner, sent.conversation_id), ("not_found", 404))
        assert await images.stored(att.image_key) is not None


async def test_deleting_a_project_removes_its_conversations_images(images):
    """KPA (reviewer, security şart 9): proje silme sohbet silmesiyle aynı temizliği yapar — projenin sohbetlerindeki
    resim nesneleri işlem sonrası bırakılır; proje dışı sohbetin resmi kalır."""
    from modules.conversations.services.projects import ProjectService
    from tests.contracts.conversations.fakes import FakeGuardChecks
    side, svc, chat = images.side, images.svc, images.chat
    projects = ProjectService(side.scope, FakeGuardChecks(), images.store)
    async with made(side) as m:
        owner = await m.person()
        project = await projects.create(owner, "Resimli proje")
        inside = [await _up(svc, owner, f"{n}.png", _png()) for n in ("bir", "iki")]
        outside = await _up(svc, owner, "dis.png", _png())
        first = await chat.ask(owner, GENERAL, None, "Bak", [inside[0].id], project_id=project.id)
        await chat.ask(owner, GENERAL, None, "Bak", [inside[1].id], project_id=project.id)
        kept = await chat.ask(owner, GENERAL, None, "Bak", [outside.id])
        assert all([await images.stored(a.image_key) for a in inside])
        assert await projects.delete(owner, project.id) == 2
        assert [await images.stored(a.image_key) for a in inside] == [None, None]
        assert await images.stored(outside.image_key) is not None
        await fails(chat.get(owner, first.conversation_id), ("not_found", 404))
        await chat.delete(owner, kept.conversation_id)
