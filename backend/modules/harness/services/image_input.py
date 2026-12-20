"""Resim girdisinin yaptırımı (GR, K4–K5; security koşul 1, 3, 11): agent-service'in her isteğinde, modele gitmeden.

Denetim sırası (public-api koşul 5; kimlik ve 413 bu katmandan önce): biçim 422 → kurum 403 → model 422 → sayı / bayt /
temizleme 422. `screen` biçimi ve kurum anahtarını `ChatService.run`'da, yönlendirmeden önce denetler (her yol);
`admit` modelin görmesini, sayıyı, baytı ve temizlemeyi çağrılan modelin yeteneğiyle denetler (düz model yolunda ad,
asistan yolunda çözülen asistanın rolü; ikinci çözümleyici yok, teslim notu 10) ve temizlenen resmi istekteki resmin
yerine yazar. Kurum anahtarı her istekte okunur (önbelleksiz); okunamazsa hata yükselir, model çağrılmaz (arızada
kapalı). Adres, bayt ve Pillow hatası loglanmaz, yanıta yazılmaz."""
from __future__ import annotations

from typing import Any

from hisar_core.errors import AppError
from hisar_core.images import BoundedImageCleaner, ImageBusyError, ImageRule, ImageTimeoutError, UnreadableImageError
from hisar_core.limits import Limit
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.image_input import (
    ImageIssue,
    invalid,
    not_allowed,
    request_images,
    unsupported,
    with_images,
)
from modules.harness.ports import TenantLimits
from modules.inference.contract import VisionSpec


class ImageInput:
    """`cleaner`: süreç başına temizleyici (eşzamanlı çözme ve süre sınırı); yoksa resim kabul edilmez (görmesiz model
    gibi 422)."""

    def __init__(self, limits: TenantLimits, cleaner: BoundedImageCleaner | None = None) -> None:
        self._limits, self._cleaner = limits, cleaner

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
