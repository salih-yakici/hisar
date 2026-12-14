"""Kurum koruma tabanı (KS T4, adım 11) ve kurum anahtarı "Korumayı tamamen kapat" (KYR, ADR-104 Ek 6 madde 5): herkes
görür, yalnızca `platform.guardrails.floor` (kurum sahibi) değiştirir — profil düzenleyen (`manage`) 403. Anahtarın
durumu `GET /guardrails/status` `protection_off`'ta; aynı değeri yeniden yazmak etkisiz (`Idempotency-Key` gerekmez)."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends

from apps.portal_api.api.guard.schemas import GuardFloorIn, GuardFloorOut, GuardProtectionIn, GuardProtectionOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.guard import get_floor_service, guard_actor_user
from hisar_core.identity import Principal
from modules.guard.services.floor import FloorService

router = APIRouter(prefix="/guardrails")


@router.get("/floor", response_model=GuardFloorOut)
async def get_floor(principal: Principal = Depends(current_principal), svc: FloorService = Depends(get_floor_service)):
    return GuardFloorOut.of_floor(await svc.get(principal))


@router.put("/floor", response_model=GuardFloorOut)
async def save_floor(body: GuardFloorIn, principal: Principal = Depends(current_principal),
                     svc: FloorService = Depends(get_floor_service), user: UUID | None = Depends(guard_actor_user)):
    return GuardFloorOut.of_floor(await svc.save(principal, body.rules.to_floor(), user))


@router.put("/protection", response_model=GuardProtectionOut)
async def set_protection(body: GuardProtectionIn, principal: Principal = Depends(current_principal),
                         svc: FloorService = Depends(get_floor_service),
                         user: UUID | None = Depends(guard_actor_user)):
    """Kapatma ve açma denetim kaydına yazılır; değişmeyen istek kayıt yazmaz."""
    return GuardProtectionOut(off=await svc.set_protection(principal, **body.model_dump(), user_id=user))
