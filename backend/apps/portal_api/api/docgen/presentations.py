"""Kurumun sunum anahtarı (GY 9e, docs/03 › Sunum şablonları): `PUT /tenants/me/presentations`,
`docgen.templates.manage`. Değişiklik `audit_log`'da (`limit.changed`, "kurum:" izi). İnce router: karar
`PresentationSettingsService`'te."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from apps.portal_api.api.docgen.schemas import PresentationsSettingIn, PresentationsSettingOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.docgen import get_presentation_settings
from hisar_core.identity import Principal
from modules.docgen.services.presentation_settings import PresentationSettingsService

router = APIRouter(prefix="/tenants/me/presentations")


@router.put("", response_model=PresentationsSettingOut)
async def set_presentations(body: PresentationsSettingIn, principal: Principal = Depends(current_principal),
                            svc: PresentationSettingsService = Depends(get_presentation_settings)):
    """Kurumun bütün asistanlarında sunum hazırlamayı açar ya da kapatır (kurulumda sunum motoru açıksa etkili)."""
    return PresentationsSettingOut(allowed=await svc.set(principal, **body.model_dump()))
