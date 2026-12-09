"""Kurum koruma tabanı (KS T4, adım 11): herkes görür, yalnızca `platform.guardrails.floor` (kurum sahibi) değiştirir
— profil düzenleyen (`manage`) 403."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends

from apps.portal_api.api.guard.schemas import GuardFloorIn, GuardFloorOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.guard import get_floor_service, guard_actor_user
from hisar_core.identity import Principal
from modules.guard.services.floor import FloorService

router = APIRouter(prefix="/guardrails/floor")


@router.get("", response_model=GuardFloorOut)
async def get_floor(principal: Principal = Depends(current_principal), svc: FloorService = Depends(get_floor_service)):
    return GuardFloorOut.of_floor(await svc.get(principal))


@router.put("", response_model=GuardFloorOut)
async def save_floor(body: GuardFloorIn, principal: Principal = Depends(current_principal),
                     svc: FloorService = Depends(get_floor_service), user: UUID | None = Depends(guard_actor_user)):
    return GuardFloorOut.of_floor(await svc.save(principal, body.rules.to_floor(), user))
