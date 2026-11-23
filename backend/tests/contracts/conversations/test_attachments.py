"""conversations `Attachments`: sohbete dosya ekleme (ANAYASA §9 sözleşme testi; DZ3 A1). Gerçek `AttachmentService`
iki bileşimle aynı testten geçer:
- sahte: `FakeWorld` kapsamı (`FakeAttachments`), `FakeRateLimiter`, `FakeDocumentReader` (metin türleri),
  `FakeSandboxFiles`;
- gerçek: `PgTenantScope` (Postgres + RLS, `conversation_attachments`), hız sınırı gerçek Redis'te
  (`RedisRateLimiter`), `ParsingDocumentReader`, ham dosya gerçek nesne deposunda (`S3SandboxFiles` → RustFS).

Kullanıcı tarafı — portalın sohbet eki uçları ve konuşma servisi şuna dayanır:
- `ceiling` gövde okunmadan önceki üst sınırdır (kurumun `chat_attachment_max_bytes`'ı);
- yalnızca metin saklanır (ad temizlenir, tür tanınır, kurumun karakter sınırında kırpılır); kod çalıştırması için
  yüklenen ekte ham dosya da kurum + ek kimliğiyle adlanan anahtarda kısa süre saklanır;
- desteklenmeyen tür `unsupported_document_type` 415, büyük dosya `document_too_large` 413, boş metin
  `empty_document` 422, saatlik sınır `rate_limited` 429, kurum kullanıcısı değilse `forbidden` 403;
- yalnızca sahibi, gönderilmemiş ekini silebilir (ham dosyası da silinir); başkasının, başka kurumun, gönderilmiş ya
  da olmayan ek `not_found` 404.
"""
from __future__ import annotations

import io
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from hisar_core.identity import Role
from hisar_core.limits import Limit
from hisar_core.ratelimit import RedisRateLimiter
from modules.conversations.contract import Attachments, Target
from modules.conversations.services.attachments import AttachmentService
from modules.knowledge.adapters.parsing_document_reader import ParsingDocumentReader
from modules.sandbox.adapters.s3_files import S3SandboxFiles
from tests.contracts.conversations.support import fails, made, make_side, user_id
from tests.contracts.knowledge.fakes import FakeDocumentReader
from tests.contracts.platform.fakes import FakeRateLimiter
from tests.contracts.sandbox.fakes import FakeSandboxFiles

TEXT = b"# Izin\n\nYillik izin 14 gun.\n"


@pytest.fixture(params=["sahte", "postgres"])
def files(request):
    """→ (yan, servis, hız sınırı, ham dosya okuyucu, dosya deposu)."""
    side = make_side(request)
    if side.fake:
        limiter, store = FakeRateLimiter(), FakeSandboxFiles()

        async def read(key):
            return store.raw.get(key)
        return SimpleNamespace(side=side, svc=AttachmentService(side.scope, limiter, FakeDocumentReader(), store),
                               limiter=limiter, read=read, store=store, reader=FakeDocumentReader())
    bucket = request.getfixturevalue("fresh_bucket")
    limiter = RedisRateLimiter(request.getfixturevalue("redis"), f"sozlesme-{uuid4().hex[:8]}:")
    store = S3SandboxFiles(bucket)
    return SimpleNamespace(side=side, svc=AttachmentService(side.scope, limiter, ParsingDocumentReader(), store),
                           limiter=limiter, read=bucket.get, store=store, reader=ParsingDocumentReader())


async def _limits(side):
    async with side.scope(side.acme) as uow:
        return await uow.effective_limits()


def _up(svc, actor, name, data, size=None, sandbox=False):
    call = svc.upload_for_sandbox if sandbox else svc.upload
    return call(actor, name, io.BytesIO(data), len(data) if size is None else size)


async def test_upload_keeps_text_only(files):
    side, svc = files.side, files.svc
    s: Attachments = svc
    limits = await _limits(side)
    async with made(side) as m:
        owner = await m.person(role=Role.MEMBER)
        assert await s.ceiling(owner) == limits[Limit.CHAT_ATTACHMENT_MAX_BYTES]
        att = await _up(s, owner, "../yol/İzin Notu.md", TEXT)
        assert (att.filename, att.doc_type, att.truncated, att.raw_key, att.conversation_id) == (
            "İzin Notu.md", "md", False, None, None)
        assert "Yillik izin 14 gun." in att.content and att.chars == len(att.content)
        async with side.scope(side.acme) as uow:
            assert [a.id for a in await uow.attachments.pending(await user_id(uow, owner), [att.id])] == [att.id]

        cap = limits[Limit.CHAT_ATTACHMENT_CHARS]
        long = await _up(s, owner, "uzun.txt", ("kelime " * (cap // 7 + 50)).encode())
        assert long.truncated is True and long.chars <= cap and long.doc_type == "txt"


async def test_upload_errors(files):
    side, svc = files.side, files.svc
    limits = await _limits(side)
    async with made(side) as m:
        owner = await m.person()
        for call, expected in (
                (_up(svc, owner, "program.exe", b"MZ\x90\x00"), ("unsupported_document_type", 415)),
                (_up(svc, owner, "izin.md", TEXT, size=limits[Limit.CHAT_ATTACHMENT_MAX_BYTES] + 1),
                 ("document_too_large", 413)),
                (_up(svc, owner, "bos.txt", b"   \n\n  "), ("empty_document", 422)),
                (_up(svc, side.actor(subject="kc-yok"), "izin.md", TEXT), ("forbidden", 403))):
            await fails(call, expected)
        bucket = f"chat-file:{side.acme}:{owner.subject}"
        used = 1                                                               # boş dosya sınıra sayıldı
        for _ in range(limits[Limit.CHAT_ATTACHMENTS_PER_HOUR] - used):
            await files.limiter.hit(bucket, limits[Limit.CHAT_ATTACHMENTS_PER_HOUR], 3600)
        await fails(_up(svc, owner, "izin.md", TEXT), ("rate_limited", 429))
        other = await m.person()
        assert (await _up(svc, other, "izin.md", TEXT)).filename == "izin.md"   # sınır kişi başına


async def test_raw_file_for_sandbox_and_delete(files):
    side, svc = files.side, files.svc
    limits = await _limits(side)
    data = b"ad;gun\nAli;14\n"
    async with made(side) as m:
        owner, someone = await m.person(role=Role.MEMBER), await m.person(role=Role.MEMBER)
        att = await _up(svc, owner, "izin.txt", data, sandbox=True)
        assert att.raw_key == f"attachments/{side.acme}/{att.id}" and await files.read(att.raw_key) == data
        async with side.scope(side.acme) as uow:
            (stored,) = await uow.attachments.pending(await user_id(uow, owner), [att.id])
        assert stored.raw_key == att.raw_key
        hours = (stored.raw_expires_at - datetime.now(UTC)).total_seconds() / 3600
        assert limits[Limit.CHAT_ATTACHMENT_RAW_TTL_H] - 1 < hours <= limits[Limit.CHAT_ATTACHMENT_RAW_TTL_H]

        other_tenant = await m.person(side.globex)
        await fails(svc.delete(someone, att.id), ("not_found", 404))
        await fails(svc.delete(other_tenant, att.id), ("not_found", 404))
        await svc.delete(owner, att.id)
        assert await files.read(att.raw_key) is None                          # ham dosya da gitti
        await fails(svc.delete(owner, att.id), ("not_found", 404))

        plain = await _up(svc, owner, "not.md", TEXT)
        sent = await _up(svc, owner, "gonderildi.md", TEXT)
        conv = await m.conversation(owner, Target("collection", side.collection))
        async with side.scope(side.acme) as uow:
            await uow.attachments.link([sent.id], conv.id, 0)
            assert [a.id for a in await uow.attachments.for_conversation(conv.id)] == [sent.id]
        await fails(svc.delete(owner, sent.id), ("not_found", 404))           # gönderilmiş ek konuşmayla gider
        await svc.delete(owner, plain.id)                                     # ham dosyasız ek

        textonly = AttachmentService(side.scope, files.limiter, files.reader, None)
        assert (await _up(textonly, owner, "izin.txt", data, sandbox=True)).raw_key is None
