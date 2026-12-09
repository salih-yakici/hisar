"""Koruma › durum (KS adım 11, K3): servis ve yargıç sağlığı (uyarı şeridi), tabanın zorladığı anlamsal kategoriler
(asistan anahtarı kilidi), kategori ve paket kataloğu, kurumun kısıtları. Herkes görür; servise ulaşılamasa da 200
(`service.reachable = false`)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from apps.portal_api.api.guard.schemas import GuardStatusOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.guard import get_status_service
from hisar_core.identity import Principal
from modules.guard.services.status import GuardStatusService

router = APIRouter(prefix="/guardrails/status")


@router.get("", response_model=GuardStatusOut)
async def status(principal: Principal = Depends(current_principal),
                 svc: GuardStatusService = Depends(get_status_service)):
    return GuardStatusOut.of_view(await svc.get(principal))
