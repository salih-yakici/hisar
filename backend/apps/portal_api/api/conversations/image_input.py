"""Kurumun sohbette resim anahtarı (GR, K4; docs/03 › Kurum): `PUT /tenants/me/image-input`, `platform.settings.manage`.
Değişiklik `audit_log`'da (`limit.changed`, "kurum:" izi); operatör değiştiremez. İnce router: karar
`ImageInputSettingsService`'te."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from apps.portal_api.api.conversations.schemas import ImageInputSettingIn, ImageInputSettingOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.conversations import get_image_input_settings
from hisar_core.identity import Principal
from modules.conversations.services.image_input_settings import ImageInputSettingsService

router = APIRouter(prefix="/tenants/me/image-input")


@router.put("", response_model=ImageInputSettingOut)
async def set_image_input(body: ImageInputSettingIn, principal: Principal = Depends(current_principal),
                          svc: ImageInputSettingsService = Depends(get_image_input_settings)):
    """Kurumun bütün yollarında sohbette resmi açar ya da kapatır (kapalıyken resim hiçbir yoldan modele gitmez)."""
    return ImageInputSettingOut(allowed=await svc.set(principal, **body.model_dump()))
