from datetime import datetime

from fastapi import APIRouter, Depends

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.schemas import OutModel
from apps.portal_api.dependencies import get_scope, get_service_probe
from apps.portal_api.views.ports import ServiceProbe
from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.identity import Principal
from hisar_core.permissions import Perm

router = APIRouter()


class ServiceStatusOut(OutModel):
    name: str
    ok: bool
    queue: int | None = None


class ActivityOut(OutModel):
    action: str
    at: datetime


@router.get("/status", response_model=list[ServiceStatusOut])
async def status(principal: Principal = Depends(current_principal), probe: ServiceProbe = Depends(get_service_probe)):
    """Panel › servis durumu. Oturum açmış her kurum kullanıcısı görür; yalnızca çalışıyor/çalışmıyor."""
    return [ServiceStatusOut(name=n, ok=ok, queue=q) for n, (ok, q) in (await probe.check()).items()]


@router.get("/activity", response_model=list[ActivityOut])
async def activity(principal: Principal = Depends(current_principal), scope: PgTenantScope = Depends(get_scope)):
    """Panel › son etkinlikler (owner/admin): eylem ve zaman; kim/ne ayrıntısı dönmez."""
    principal.require(Perm.ANALYTICS_VIEW)
    async with scope(principal.tenant_id) as uow:
        rows = await uow.audit.recent(12, exclude_prefixes=("auth.", "tenant."))
    return [ActivityOut(action=a, at=t) for a, t in rows]
