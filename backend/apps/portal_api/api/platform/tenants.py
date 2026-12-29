"""Kurum özeti (`/tenants/me`, platform)."""
from fastapi import APIRouter, Depends, Request, Response

from apps.portal_api.api.images import WEBP, webp_response
from apps.portal_api.api.platform.schemas import TenantLimitsOut, TenantLogoOut, TenantMeOut, TimezoneIn, TimezoneOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.uploads import UPLOAD_BODY, single_file
from apps.portal_api.wiring.platform import get_tenant_logo_service, get_tenant_service
from hisar_core.identity import Principal
from modules.platform.services.tenant import TenantService
from modules.platform.services.tenant_logo import TenantLogoService, too_large
from modules.studio.contract import SkillKind, body_max_for

router = APIRouter(prefix="/tenants")

@router.get("/me", response_model=TenantMeOut)
async def me(principal: Principal = Depends(current_principal), svc: TenantService = Depends(get_tenant_service)):
    view = await svc.me(principal)
    flags = {k: v for k, v in vars(view).items() if k not in ("tenant", "limits")}   # alan adları aynı (S10)
    limits = {k.value: v for k, v in view.limits.items()}
    format_max = body_max_for(SkillKind.FORMAT, limits["skill_body_max_chars"])
    return TenantMeOut(**view.tenant.__dict__, **flags,
                       limits=TenantLimitsOut.model_validate({**limits, "skill_format_body_max_chars": format_max}))


@router.put("/me/timezone", response_model=TimezoneOut)
async def set_timezone(body: TimezoneIn, principal: Principal = Depends(current_principal),
                       svc: TenantService = Depends(get_tenant_service)):
    """Kurumun saat dilimi (`platform.settings.manage`): görev zamanlaması, günlük görev kotası, aylık bütçe, analitik
    gün / saat ve sesli toplu işin gece penceresi bu dilimle (DZ3 A5)."""
    return TimezoneOut(timezone=await svc.set_timezone(principal, body.timezone))


@router.put("/me/logo", response_model=TenantLogoOut, openapi_extra=UPLOAD_BODY)
async def save_logo(request: Request, principal: Principal = Depends(current_principal),
                    svc: TenantLogoService = Depends(get_tenant_logo_service)):
    """Kurum logosu (`platform.settings.manage`): PNG / JPEG / WebP, en çok `tenant_logo_max_bytes`. Oranı korunarak
    küçültülür ve WebP'ye çevrilir (meta veri silinir). Gövde boyutu okunmadan denetlenir."""
    ceiling = await svc.ceiling(principal)
    async with single_file(request, ceiling, too_large(ceiling)) as file:
        data = await file.read(ceiling + 1)
    return TenantLogoOut(logo=await svc.save(principal, data))


@router.delete("/me/logo", status_code=204)
async def delete_logo(principal: Principal = Depends(current_principal),
                      svc: TenantLogoService = Depends(get_tenant_logo_service)):
    """Logoyu kaldır (`platform.settings.manage`); logo yoksa da 204."""
    await svc.delete(principal)
    return Response(status_code=204)


@router.get("/me/logo.webp", response_class=Response, responses=WEBP)
async def logo_image(request: Request, principal: Principal = Depends(current_principal),
                     svc: TenantLogoService = Depends(get_tenant_logo_service)):
    """Kurum logosu (`conversations.chat.use`). Tarayıcı her seferinde ETag ile sorar: kurum değiştirince eskisi
    görünmez."""
    image, sha = await svc.image(principal)
    return webp_response(request, image, sha, "private, no-cache")
