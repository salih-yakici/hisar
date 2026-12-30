"""Kurumun koşu ayrıntısı ayarı (KAY, ADR-112): /settings/run-detail (`analytics.run_detail.settings`). İnce router:
karar `RunDetailSettingsService`'te."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from apps.portal_api.api.harness.schemas import RunDetailSettingsIn, RunDetailSettingsOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.tasks import get_run_detail_settings
from hisar_core.identity import Principal
from modules.harness.services.run_detail_settings import RunDetailSettingsService

router = APIRouter(prefix="/settings/run-detail")


@router.get("", response_model=RunDetailSettingsOut)
async def run_detail_settings(principal: Principal = Depends(current_principal),
                              svc: RunDetailSettingsService = Depends(get_run_detail_settings)):
    return RunDetailSettingsOut.of(await svc.view(principal))


@router.put("", response_model=RunDetailSettingsOut)
async def set_run_detail(body: RunDetailSettingsIn, principal: Principal = Depends(current_principal),
                         svc: RunDetailSettingsService = Depends(get_run_detail_settings)):
    """Kaydı açar / kapatır ve saklama süresini değiştirir; sonraki koşulardan geçerli."""
    return RunDetailSettingsOut.of(await svc.set(principal, **body.model_dump()))
