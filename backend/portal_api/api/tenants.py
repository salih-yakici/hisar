from fastapi import APIRouter, Depends

from hisar_core.identity import Principal
from portal_api.api.schemas import TenantMeOut
from portal_api.api.security import current_principal
from portal_api.dependencies import get_tenant_service
from portal_api.services.tenant_service import TenantService

router = APIRouter(prefix="/tenants")


@router.get("/me", response_model=TenantMeOut)
async def me(principal: Principal = Depends(current_principal), svc: TenantService = Depends(get_tenant_service)):
    view = await svc.me(principal)
    return TenantMeOut(**view.tenant.__dict__, limits={k.value: v for k, v in view.limits.items()})
