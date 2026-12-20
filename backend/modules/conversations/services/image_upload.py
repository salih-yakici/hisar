"""Sohbet resmi kabulü ve nesne silme (GR, K4–K8). Denetim sırası: kurum kullanıcısı (403) → boyut (413) → kurum
anahtarı (403 `image_input_not_allowed`) → kurulumda görme modeli (422 `image_input_unsupported`) → depo tanımlı mı
(503 `image_store_disabled`) → saatlik sınır (429) → temizleme (422 `parse_failed`; çözme sınırı doluysa 429). Nesne
satırdan önce yazılır: satır yazılamazsa nesne silinir, silinemezse süpürücü yetim olarak toplar. Dosya adı ve içerik
loglanmaz (ANAYASA §7.7)."""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import uuid4

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.images import BoundedImageCleaner, ImageBusyError, ImageRule, ImageTimeoutError, UnreadableImageError
from hisar_core.limits import Limit
from modules.conversations.contract import Attachment, ImageStore, image_key
from modules.conversations.domain.attachment import unreadable
from modules.conversations.domain.image import FORMATS, not_allowed, store_disabled, unsupported
from modules.conversations.ports import ConversationsScope
from modules.conversations.services.actors import current_user_id

log = logging.getLogger("hisar.conversations")


@dataclass(frozen=True)
class ImageIntake:
    """Bileşimin verdiği resim kabulü: depo (sır tanımsızsa None), süreç başına temizleyici ve yükleme kenarı
    (katalogdaki görme modellerinin en büyük `max_side`'ı; görme modeli yoksa None: resim kabul edilmez)."""
    store: ImageStore | None
    cleaner: BoundedImageCleaner
    max_side: int | None

    async def release(self, keys: list[str]) -> None:
        """Satırı silinen resimlerin nesneleri (işlem sonrası). Hata yutulmaz ama isteği bozmaz: loglanır, yetim
        nesneyi süpürücü toplar (docs/02 › Silme davranışı)."""
        await release_images(self.store, keys)


async def release_images(store: ImageStore | None, keys: list[str]) -> None:
    if not keys or store is None:
        return
    try:
        await store.delete(keys)
    except AppError:
        log.warning("conversations.image_delete_failed", extra={"objects": len(keys)}, exc_info=True)


async def store_image(scope: ConversationsScope, intake: ImageIntake, actor: Principal, filename: str, data: bytes,
                      size: int, allow_one: Callable[[Principal, int], Awaitable[None]]) -> Attachment:
    async with scope(actor.tenant_id) as uow:
        user_id = await current_user_id(uow, actor)
        limits = await uow.effective_limits()
        allowed = await uow.limits.get(actor.tenant_id, Limit.IMAGE_INPUT_ALLOWED) == 1
    max_bytes = limits[Limit.CHAT_ATTACHMENT_MAX_BYTES]
    if max(size, len(data)) > max_bytes:
        raise AppError("document_too_large", 413, f"Dosya en fazla {max_bytes} bayt")
    if not allowed:
        raise not_allowed()
    if intake.max_side is None:
        raise unsupported()
    if intake.store is None:
        raise store_disabled()
    await allow_one(actor, limits[Limit.CHAT_ATTACHMENTS_PER_HOUR])
    try:
        cleaned = await intake.cleaner.clean(data, ImageRule(FORMATS, intake.max_side, max_bytes))
    except ImageBusyError:
        raise AppError("rate_limited", 429, "Şu an çok sayıda resim işleniyor; biraz sonra tekrar dene") from None
    except (UnreadableImageError, ImageTimeoutError):
        raise unreadable("parse_failed") from None
    attachment_id = uuid4()
    key = image_key(actor.tenant_id, actor.subject, attachment_id)
    await intake.store.put(key, cleaned)
    try:
        async with scope(actor.tenant_id) as uow:
            return await uow.attachments.create_image(user_id, attachment_id, filename, key)
    except BaseException:
        await release_images(intake.store, [key])
        raise
