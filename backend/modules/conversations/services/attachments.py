"""Sohbete dosya ekleme (ADR-038): dosya tanınır (uzantı + imza), zip bombası denetlenir, metin çıkarılır (OCR yok)
ve konuşma toplamı sınırında kırpılır. Ham dosya saklanmaz — yalnızca kod çalıştırması açık asistan için istenirse
kısa süre (ADR-042); metin içeriği loglanmaz (ANAYASA §7.7)."""
from __future__ import annotations

import asyncio
import mimetypes
from dataclasses import replace
from typing import BinaryIO
from uuid import UUID

from hisar_core.archive import ArchiveTooLarge, bounds_from, check_archive
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.ratelimit import PER_HOUR, RateBucket
from modules.conversations.contract import Attachment
from modules.conversations.domain.attachment import PARSE_TIMEOUT_S, clip, unreadable
from modules.conversations.ports import ConversationsScope, RateLimiter
from modules.knowledge.contract import DocumentReader, DocumentUnreadable, clean_filename
from modules.sandbox.contract import SandboxFiles

CHAT_FILE_BUCKET = RateBucket("chat-file", PER_HOUR, "chat_attachments_per_hour")     # kişi başına


class AttachmentService:
    def __init__(self, scope: ConversationsScope, limiter: RateLimiter, reader: DocumentReader,
                 files: SandboxFiles | None = None) -> None:
        self._scope, self._limiter, self._reader, self._files = scope, limiter, reader, files

    async def ceiling(self, actor: Principal) -> int:
        """Kurumun `chat_attachment_max_bytes`'ı: gövde okunmadan önceki üst sınır (router)."""
        async with self._scope(actor.tenant_id) as uow:
            return (await uow.effective_limits())[Limit.CHAT_ATTACHMENT_MAX_BYTES]

    async def upload(self, actor: Principal, raw_filename: str | None, file: BinaryIO, size: int) -> Attachment:
        """Yalnızca metin saklanır; dosyanın kendisi saklanmaz."""
        attachment, _ = await self._extract(actor, raw_filename, file, size)
        return attachment

    async def upload_for_sandbox(self, actor: Principal, raw_filename: str | None, file: BinaryIO,
                                 size: int) -> Attachment:
        """Hedef asistanda kod çalıştırma açık (ADR-042): metne ek olarak ham dosya da kısa süre
        (chat_attachment_raw_ttl_h) saklanır ve yalnızca bu kullanıcının o sohbetindeki sandbox'a girer; süre dolunca
        süpürücü siler. Sandbox dosya deposu bağlı değilse `upload` gibi (yalnızca metin)."""
        attachment, data = await self._extract(actor, raw_filename, file, size)
        if self._files is None:
            return attachment
        key = f"attachments/{actor.tenant_id}/{attachment.id}"
        await self._files.put_raw(key, data, _content_type(attachment.filename))
        async with self._scope(actor.tenant_id) as uow:
            ttl = (await uow.effective_limits())[Limit.CHAT_ATTACHMENT_RAW_TTL_H]
            await uow.attachments.set_raw(attachment.id, key, ttl)
        return replace(attachment, raw_key=key)

    async def _extract(self, actor: Principal, raw_filename: str | None, file: BinaryIO,
                       size: int) -> tuple[Attachment, bytes]:
        """Tanı, sınırla, metni çıkar, kaydet: (ek, ham bayt)."""
        filename = clean_filename(raw_filename)
        doc_type = self._reader.detect(filename, file)
        if doc_type is None:
            raise AppError("unsupported_document_type", 415,
                           "Desteklenen türler: PDF, DOCX, XLSX, PPTX, HTML, MD, TXT (uzantı ve içerik uyuşmalı)")
        async with self._scope(actor.tenant_id) as uow:
            user_id = await _user_id(uow, actor)
            limits = await uow.effective_limits()
        if size > limits[Limit.CHAT_ATTACHMENT_MAX_BYTES]:
            raise AppError("document_too_large", 413, f"Dosya en fazla {limits[Limit.CHAT_ATTACHMENT_MAX_BYTES]} bayt")
        file.seek(0)
        try:
            check_archive(file, bounds_from(limits))
        except ArchiveTooLarge as exc:
            raise AppError("archive_too_large", 413, f"Dosya açıldığında çok büyük: {exc.detail}") from None
        if not await self._limiter.hit(CHAT_FILE_BUCKET.key(actor.tenant_id, actor.subject),
                                       limits[Limit.CHAT_ATTACHMENTS_PER_HOUR], CHAT_FILE_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Saatlik dosya ekleme sınırı doldu")
        file.seek(0)
        data = file.read()
        try:
            text = await asyncio.wait_for(asyncio.to_thread(self._reader.plain_text, doc_type, data), PARSE_TIMEOUT_S)
        except DocumentUnreadable as exc:
            raise unreadable(exc.code) from None
        except TimeoutError:
            raise AppError("parse_failed", 422, "Dosya zamanında okunamadı; daha küçük bir dosya dene") from None
        content, truncated = clip(text, limits[Limit.CHAT_ATTACHMENT_CHARS])
        if not content.strip():
            raise unreadable("empty_document")
        async with self._scope(actor.tenant_id) as uow:
            return await uow.attachments.create(user_id, filename, doc_type, content, truncated), data

    async def delete(self, actor: Principal, attachment_id: UUID) -> None:
        """Gönderilmemiş eki kaldır (gönderilmiş ek konuşmayla birlikte silinir)."""
        async with self._scope(actor.tenant_id) as uow:
            deleted = await uow.attachments.delete_pending(await _user_id(uow, actor), attachment_id)
        if not deleted:
            raise AppError("not_found", 404, "Ek bulunamadı")
        if isinstance(deleted, str) and self._files is not None:
            await self._files.delete_raw(deleted)


async def _user_id(uow, actor: Principal) -> UUID:
    user = await uow.users.get_by_subject(actor.subject)
    if user is None:
        raise AppError("forbidden", 403, "Kurum kullanıcısı değil")
    return user.id


def _content_type(filename: str) -> str:
    return mimetypes.guess_type(filename)[0] or "application/octet-stream"
