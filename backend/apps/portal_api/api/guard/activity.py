"""Koruma › Etkinlik (KS adım 11): son 7 / 30 günde işaret, engel, "uygulansaydı" ve "denetlenmedi" sayıları; yalnızca
etiket ve sayı, metin yok. Herkes görür."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from apps.portal_api.api.guard.schemas import GuardActivityOut, GuardActivityRowOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.guard import get_activity_service
from hisar_core.identity import Principal
from modules.guard.services.activity import ActivityService

router = APIRouter(prefix="/guardrails/activity")


@router.get("", response_model=GuardActivityOut)
async def activity(days: int = Query(7, description="7 ya da 30"), principal: Principal = Depends(current_principal),
                   svc: ActivityService = Depends(get_activity_service)):
    rows = await svc.summary(principal, days)
    return GuardActivityOut(days=days, rows=[GuardActivityRowOut.of_count(c) for c in rows])
