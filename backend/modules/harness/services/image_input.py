"""Resim girdisinin yaptırımı (GR, K4–K5; security koşul 1, 3, 11): agent-service'in her isteğinde, modele gitmeden.

Denetim sırası (public-api koşul 5; kimlik ve 413 bu katmandan önce): biçim 422 → kurum 403 → model 422 → sayı / bayt /
temizleme 422. `screen` biçimi ve kurum anahtarını `ChatService.run`'da, yönlendirmeden önce denetler (her yol);
`admit` modelin görmesini, sayıyı, baytı ve temizlemeyi çağrılan modelin yeteneğiyle denetler (düz model yolunda ad,
asistan yolunda çözülen asistanın rolü; ikinci çözümleyici yok, teslim notu 10) ve temizlenen resmi istekteki resmin
yerine yazar. Kurum anahtarı her istekte okunur (önbelleksiz); okunamazsa hata yükselir, model çağrılmaz (arızada
kapalı). Adres, bayt ve Pillow hatası loglanmaz, yanıta yazılmaz.

`for_run` (asistan yolu, koşu başında): API resminin temizlenmiş baytı ya da portal sohbetinin resim ekleri
(`metadata.attachments`, yalnızca portal sohbet anahtarında; security koşul 8) → `RunImages`. Portalda kurum anahtarı
ve modelin görmesi her koşuda yeniden okunur: bu iletinin yeni resmi kurum kapalıyken 403, görmesiz modelde 422; eski
resim o durumda yalnızca adıyla gider. `max_images`'ı aşan en eski resim adıyla kalır. Bayt kurum önekli
okuyucudan (conversations sözleşmesi); okuyucu yoksa ya da depo hata verirse resim adıyla gider, hata `exc_info` ile
loglanır (anahtar ve ad loglanmaz)."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from hisar_core.errors import AppError
from hisar_core.images import BoundedImageCleaner, ImageBusyError, ImageRule, ImageTimeoutError, UnreadableImageError
from hisar_core.limits import Limit
from modules.conversations.contract import ImageReader
from modules.harness.domain.attachments import AttachedImage, read_images
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.image_input import (
    ImageIssue,
    invalid,
    not_allowed,
    request_images,
    unsupported,
    with_images,
)
from modules.harness.domain.run_images import RunImage, RunImages
from modules.harness.ports import TenantLimits
from modules.inference.contract import VisionSpec

log = logging.getLogger("hisar.agent")


class ImageInput:
    """`cleaner`: süreç başına temizleyici (eşzamanlı çözme ve süre sınırı); yoksa resim kabul edilmez (görmesiz model
    gibi 422)."""

    def __init__(self, limits: TenantLimits, cleaner: BoundedImageCleaner | None = None,
                 reader: ImageReader | None = None) -> None:
        """`reader`: portal resminin baytı (agent-images kullanıcısı); yoksa portal resmi yalnızca adıyla gider."""
        self._limits, self._cleaner, self._reader = limits, cleaner, reader

    async def screen(self, caller: CallerKey, body: dict[str, Any], *, parts_allowed: bool) -> None:
        """Biçim (422) ve kurum anahtarı (403). `parts_allowed`: yalnızca müşteri API anahtarı ve OpenAI biçimi."""
        if request_images(body.get("messages"), parts_allowed=parts_allowed) and await self._limits.get(
                caller.tenant_id, Limit.IMAGE_INPUT_ALLOWED) != 1:
            raise not_allowed()

    async def admit(self, caller: CallerKey, body: dict[str, Any], vision: VisionSpec | None) -> dict[str, Any]:
        """Model (422 `image_input_unsupported`) → sayı → bayt → temizleme (422). Resimsiz istek aynen döner; resimli
        istekte temizlenmiş resimlerle yeni gövde."""
        images = request_images(body.get("messages"), parts_allowed=True)
        if not images:
            return body
        if vision is None or self._cleaner is None:
            raise unsupported()
        if len(images) > vision.max_images:
            raise invalid("messages", ImageIssue.COUNT)
        max_bytes = await self._limits.get(caller.tenant_id, Limit.CHAT_ATTACHMENT_MAX_BYTES)
        if oversized := next((i for i in images if len(i.data) > max_bytes), None):
            raise invalid(oversized.field, ImageIssue.SIZE)
        cleaned: list[bytes] = []
        for image in images:
            try:
                cleaned.append(await self._cleaner.clean(
                    image.data, ImageRule(frozenset({image.format}), vision.max_side, max_bytes)))
            except ImageBusyError:
                raise AppError("rate_limited", 429, "Şu an çok sayıda resim işleniyor; biraz sonra tekrar deneyin") \
                    from None
            except (UnreadableImageError, ImageTimeoutError):
                raise invalid(image.field, ImageIssue.UNREADABLE) from None
        return with_images(body, images, cleaned)

    async def for_run(self, caller: CallerKey, body: dict[str, Any], vision: VisionSpec | None
                      ) -> tuple[dict[str, Any], RunImages | None]:
        """Asistan yolu: `admit` sonrası gövde ve koşunun resimleri (yoksa None). `caller`: çözülmüş çağıran."""
        body = await self.admit(caller, body, vision)
        if vision is not None and (cleaned := request_images(body.get("messages"), parts_allowed=True)):
            return body, RunImages(tuple(RunImage(n, data=i.data) for n, i in enumerate(cleaned, 1)),
                                   vision.image_tokens)
        attached = read_images(body) if caller.is_portal_chat else []        # API anahtarında yok sayılır
        return body, await self._portal(caller, attached, vision) if attached else None

    async def _portal(self, caller: CallerKey, attached: list[AttachedImage], vision: VisionSpec | None) -> RunImages:
        allowed = await self._limits.get(caller.tenant_id, Limit.IMAGE_INPUT_ALLOWED) == 1
        if any(a.current for a in attached):
            if not allowed:
                raise not_allowed()
            if vision is None:
                raise unsupported()
        keyed = [i for i, a in enumerate(attached) if a.key] if allowed and vision is not None else []
        chosen = keyed[-vision.max_images:] if vision is not None else []    # sınırı aşan en eski resim adıyla
        read = await asyncio.gather(*(self._read(caller, attached[i].key or "") for i in chosen))
        data = dict(zip(chosen, read, strict=True))
        return RunImages(tuple(RunImage(i + 1, a.name, data.get(i)) for i, a in enumerate(attached)),
                         vision.image_tokens if vision is not None else 0)

    async def _read(self, caller: CallerKey, key: str) -> bytes | None:
        if self._reader is None:
            log.warning("agent.image_store_disabled")
            return None
        try:
            return await self._reader.read(caller.tenant_id, key)
        except AppError:
            log.warning("agent.image_read_failed", exc_info=True)
            return None
