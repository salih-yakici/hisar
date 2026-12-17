"""Kurumun web araması ayarı (WA, ADR-107): /tenants/me/web-search. Okuma asistan düzenleyenin, değiştirme kurum
ayarı izninin (`harness.tasks.limits`); değişiklik `audit_log`'da (`limit.changed`, "kurum:" izi)."""
from fastapi import APIRouter, Depends

from apps.portal_api.api.harness.schemas import WebSearchSettingsIn, WebSearchSettingsOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.tasks import get_web_search_settings
from hisar_core.identity import Principal
from modules.harness.services.web_search_settings import WebSearchSettingsService

router = APIRouter(prefix="/tenants/me/web-search")


@router.get("", response_model=WebSearchSettingsOut)
async def web_search_settings(principal: Principal = Depends(current_principal),
                              svc: WebSearchSettingsService = Depends(get_web_search_settings)):
    return WebSearchSettingsOut.model_validate(await svc.view(principal))


@router.put("", response_model=WebSearchSettingsOut)
async def set_web_search(body: WebSearchSettingsIn, principal: Principal = Depends(current_principal),
                         svc: WebSearchSettingsService = Depends(get_web_search_settings)):
    """Kurum açar ya da kapatır (varsayılan kapalı); sorgu yurt dışındaki arama hizmetine gider (ADR-107)."""
    return WebSearchSettingsOut.model_validate(await svc.set(principal, **body.model_dump()))
