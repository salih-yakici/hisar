"""Kurum özeti (`/tenants/me`, platform)."""
from fastapi import APIRouter, Depends

from apps.portal_api.api.platform.schemas import TenantMeOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.dependencies import (
    get_tenant_service,
)
from hisar_core.identity import Principal
from modules.platform.services.tenant import TenantService

router = APIRouter(prefix="/tenants")

@router.get("/me", response_model=TenantMeOut)
async def me(principal: Principal = Depends(current_principal), svc: TenantService = Depends(get_tenant_service)):
    view = await svc.me(principal)
    return TenantMeOut(**view.tenant.__dict__, limits={k.value: v for k, v in view.limits.items()},
                       question_insights=view.question_insights, general_assistant=view.general_assistant)
