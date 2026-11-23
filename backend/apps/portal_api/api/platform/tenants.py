"""Kurum özeti (`/tenants/me`, platform)."""
from fastapi import APIRouter, Depends

from apps.portal_api.api.platform.schemas import TenantLimitsOut, TenantMeOut, TimezoneIn, TimezoneOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.platform import get_tenant_service
from hisar_core.identity import Principal
from modules.platform.services.tenant import TenantService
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
