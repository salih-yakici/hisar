"""Sohbete dosya ekleme (ADR-038): dosya tanınır (uzantı + imza), zip bombası denetlenir, metin çıkarılır (OCR yok)
ve konuşma toplamı sınırında kırpılır. Ham dosya saklanmaz — yalnızca kod çalıştırması açık asistan için istenirse
kısa süre (ADR-042); metin içeriği loglanmaz (ANAYASA §7.7).

Resim (GR, K4–K8): PNG / JPEG / WebP kurum anahtarı açıksa kabul edilir; temizlenir (biçim izin listesi, ilk kare,
yön, uzun kenar, meta verisiz WebP) ve kurumun deposunda konuşmayla yaşar. Hedef asistan burada bilinmez: modelin
görmesi gönderimde ve koşuda denetlenir. `raw=true` resimde etkisizdir (sandbox'a girmez)."""
from __future__ import annotations

import asyncio
import mimetypes
from dataclasses import replace
from typing import BinaryIO
from uuid import UUID

from hisar_core.archive import ArchiveTooLargeError, bounds_from, check_archive
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.ratelimit import PER_HOUR, RateBucket
from modules.conversations.contract import Attachment
from modules.conversations.domain.attachment import PARSE_TIMEOUT_S, clip, unreadable
from modules.conversations.domain.image import image_format
from modules.conversations.ports import ConversationsScope, RateLimiter
from modules.conversations.services.actors import current_user_id
from modules.conversations.services.image_upload import ImageIntake, store_image
from modules.knowledge.contract import DocumentReader, DocumentUnreadableError, clean_filename
from modules.sandbox.contract import SandboxFiles

CHAT_FILE_BUCKET = RateBucket("chat-file", PER_HOUR, "chat_attachments_per_hour")     # kişi başına
_SIGNATURE_BYTES = 16


class AttachmentService:
    def __init__(self, scope: ConversationsScope, limiter: RateLimiter, reader: DocumentReader,
                 files: SandboxFiles | None = None, images: ImageIntake | None = None) -> None:
        """`images`: sohbet resmi kabulü (GR); yoksa resim metin eki gibi tanınmaz (415)."""
        self._scope, self._limiter, self._reader, self._files = scope, limiter, reader, files
        self._images = images

    async def ceiling(self, actor: Principal) -> int:
        """Kurumun `chat_attachment_max_bytes`'ı: gövde okunmadan önceki üst sınır (router)."""
        async with self._scope(actor.tenant_id) as uow:
            return (await uow.effective_limits())[Limit.CHAT_ATTACHMENT_MAX_BYTES]

    async def upload(self, actor: Principal, raw_filename: str | None, file: BinaryIO, size: int) -> Attachment:
        """Yalnızca metin saklanır; dosyanın kendisi saklanmaz. Resim temizlenip kurumun deposunda saklanır (GR)."""
        if (image := await self._image(actor, raw_filename, file, size)) is not None:
            return image
        attachment, _ = await self._extract(actor, raw_filename, file, size)
        return attachment

    async def upload_for_sandbox(self, actor: Principal, raw_filename: str | None, file: BinaryIO,
                                 size: int) -> Attachment:
        """Hedef asistanda kod çalıştırma açık (ADR-042): metne ek olarak ham dosya da kısa süre
        (chat_attachment_raw_ttl_h) saklanır ve yalnızca bu kullanıcının o sohbetindeki sandbox'a girer; süre dolunca
        süpürücü siler. Sandbox dosya deposu bağlı değilse `upload` gibi (yalnızca metin). Resim sandbox'a girmez:
        `upload` gibi (GR)."""
        if (image := await self._image(actor, raw_filename, file, size)) is not None:
            return image
        attachment, data = await self._extract(actor, raw_filename, file, size)
        if self._files is None:
            return attachment
        key = f"attachments/{actor.tenant_id}/{attachment.id}"
        await self._files.put_raw(key, data, _content_type(attachment.filename))
        async with self._scope(actor.tenant_id) as uow:
            ttl = (await uow.effective_limits())[Limit.CHAT_ATTACHMENT_RAW_TTL_H]
            await uow.attachments.set_raw(attachment.id, key, ttl)
        return replace(attachment, raw_key=key)

    async def _image(self, actor: Principal, raw_filename: str | None, file: BinaryIO,
                     size: int) -> Attachment | None:
        """Resimse temizleyip saklar; resim değilse None (metin eki yolu)."""
        if self._images is None:
            return None
        filename = clean_filename(raw_filename)
        file.seek(0)
        kind = image_format(filename, file.read(_SIGNATURE_BYTES))
        if kind is None:
            return None
        file.seek(0)
        return await store_image(self._scope, self._images, actor, filename, file.read(), size, self._allow_one)

    async def _allow_one(self, actor: Principal, per_hour: int) -> None:
        if not await self._limiter.hit(CHAT_FILE_BUCKET.key(actor.tenant_id, actor.subject), per_hour,
                                       CHAT_FILE_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Saatlik dosya ekleme sınırı doldu")

    async def _extract(self, actor: Principal, raw_filename: str | None, file: BinaryIO,
                       size: int) -> tuple[Attachment, bytes]:
        """Tanı, sınırla, metni çıkar, kaydet: (ek, ham bayt)."""
        filename = clean_filename(raw_filename)
        doc_type = self._reader.detect(filename, file)
        if doc_type is None:
            raise AppError("unsupported_document_type", 415,
                           "Desteklenen türler: PDF, DOCX, XLSX, PPTX, HTML, MD, TXT; resim: PNG, JPEG, WebP "
                           "(uzantı ve içerik uyuşmalı)")
        async with self._scope(actor.tenant_id) as uow:
            user_id = await current_user_id(uow, actor)
            limits = await uow.effective_limits()
        if size > limits[Limit.CHAT_ATTACHMENT_MAX_BYTES]:
            raise AppError("document_too_large", 413, f"Dosya en fazla {limits[Limit.CHAT_ATTACHMENT_MAX_BYTES]} bayt")
        file.seek(0)
        try:
            check_archive(file, bounds_from(limits))
        except ArchiveTooLargeError as exc:
            raise AppError("archive_too_large", 413, f"Dosya açıldığında çok büyük: {exc.detail}") from None
        await self._allow_one(actor, limits[Limit.CHAT_ATTACHMENTS_PER_HOUR])
        file.seek(0)
        data = file.read()
        try:
            text = await asyncio.wait_for(asyncio.to_thread(self._reader.plain_text, doc_type, data), PARSE_TIMEOUT_S)
        except DocumentUnreadableError as exc:
            raise unreadable(exc.code) from None
        except TimeoutError:
            raise AppError("parse_failed", 422, "Dosya zamanında okunamadı; daha küçük bir dosya dene") from None
        content, truncated = clip(text, limits[Limit.CHAT_ATTACHMENT_CHARS])
        if not content.strip():
            raise unreadable("empty_document")
        async with self._scope(actor.tenant_id) as uow:
            return await uow.attachments.create(user_id, filename, doc_type, content, truncated=truncated), data

    async def delete(self, actor: Principal, attachment_id: UUID) -> None:
        """Gönderilmemiş eki kaldır (gönderilmiş ek konuşmayla birlikte silinir); ham dosyası ya da resmi işlem
        sonrası silinir (silinemezse süpürücü toplar)."""
        async with self._scope(actor.tenant_id) as uow:
            deleted = await uow.attachments.delete_pending(await current_user_id(uow, actor), attachment_id)
        if deleted is None:
            raise AppError("not_found", 404, "Ek bulunamadı")
        if deleted.raw_key and self._files is not None:
            await self._files.delete_raw(deleted.raw_key)
        if deleted.image_key and self._images is not None:
            await self._images.release([deleted.image_key])


def _content_type(filename: str) -> str:
    return mimetypes.guess_type(filename)[0] or "application/octet-stream"
