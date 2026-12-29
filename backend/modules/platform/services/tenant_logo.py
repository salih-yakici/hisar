"""Kurum logosu (IKK): `platform.settings.manage` yükler ve kaldırır, sohbeti kullanan görür. Yalnızca oranı korunarak
küçültülmüş, meta verisiz WebP saklanır; ham dosya ve dosya adı saklanmaz, denetim kaydında yalnız bayt sayısı."""
from __future__ import annotations

import hashlib

from hisar_core.errors import AppError, Shared
from hisar_core.identity import Principal
from hisar_core.images import (
    STORED_IMAGE_MAX_BYTES,
    BoundedImageCleaner,
    ImageBusyError,
    ImageRule,
    ImageTimeoutError,
    UnreadableImageError,
)
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.ports import PlatformScope

RULE = ImageRule(frozenset({"PNG", "JPEG", "WEBP"}), max_side=512, max_bytes=STORED_IMAGE_MAX_BYTES)


def too_large(max_bytes: int) -> AppError:
    return AppError("payload_too_large", 413, f"Logo en fazla {max_bytes} bayt")


class TenantLogoService:
    def __init__(self, scope: PlatformScope, cleaner: BoundedImageCleaner) -> None:
        self._scope, self._cleaner = scope, cleaner

    async def ceiling(self, principal: Principal) -> int:
        """Yüklenen dosyanın bayt sınırı; gövde okunmadan sorulur."""
        principal.require(Perm.SETTINGS_MANAGE)
        async with self._scope(principal.tenant_id) as uow:
            return (await uow.effective_limits())[Limit.TENANT_LOGO_MAX_BYTES]

    async def save(self, principal: Principal, data: bytes) -> str | None:
        """Logoyu değiştirir; yeni sürümü döner."""
        max_bytes = await self.ceiling(principal)
        if len(data) > max_bytes:
            raise too_large(max_bytes)
        image = await self._clean(data)
        async with self._scope(principal.tenant_id) as uow:
            await uow.tenant_logo.save(image, hashlib.sha256(image).hexdigest())
            await uow.audit.append("tenant.logo_changed", resource=str(principal.tenant_id), actor_type="user",
                                   detail={"by": principal.subject, "bytes": len(image)})
            return await uow.tenant_logo.version()

    async def delete(self, principal: Principal) -> None:
        principal.require(Perm.SETTINGS_MANAGE)
        async with self._scope(principal.tenant_id) as uow:
            if await uow.tenant_logo.delete():
                await uow.audit.append("tenant.logo_removed", resource=str(principal.tenant_id), actor_type="user",
                                       detail={"by": principal.subject})

    async def image(self, principal: Principal) -> tuple[bytes, str]:
        principal.require(Perm.CHAT_USE)
        async with self._scope(principal.tenant_id) as uow:
            found = await uow.tenant_logo.get()
        if found is None:
            raise AppError.shared(Shared.NOT_FOUND, "Kurum logosu yok")
        return found

    async def _clean(self, data: bytes) -> bytes:
        try:
            image = await self._cleaner.clean(data, RULE)
        except ImageBusyError:
            raise AppError("rate_limited", 429, "Şu an çok sayıda resim işleniyor; biraz sonra tekrar dene") from None
        except (UnreadableImageError, ImageTimeoutError):
            raise AppError("tenant_logo_invalid", 422, "Logo okunamadı; PNG, JPEG ya da WebP yükle") from None
        if len(image) > STORED_IMAGE_MAX_BYTES:
            raise AppError("tenant_logo_invalid", 422, "Logo çok ayrıntılı; daha sade bir görsel yükle")
        return image
