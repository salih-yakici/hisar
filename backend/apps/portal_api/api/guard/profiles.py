"""Koruma profilleri (KS adım 11, docs/03 › Koruma): herkes görür (`platform.guardrails.view`), `manage` değiştirir.
Varsayılan profil silinmez (409), kullanılan profil silinmez (409 `guard_profile_in_use`); başka kurumun profili 404.
İnce router: karar `ProfilesService`'te."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.guard.schemas import GuardProfileIn, GuardProfileOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.guard import get_profiles_service, guard_actor_user
from hisar_core.http import IdempotencyKey
from hisar_core.identity import Principal
from modules.guard.services.profiles import ProfilesService

router = APIRouter(prefix="/guardrails/profiles")


@router.get("", response_model=list[GuardProfileOut])
async def list_profiles(principal: Principal = Depends(current_principal),
                        svc: ProfilesService = Depends(get_profiles_service)):
    return [GuardProfileOut.of_profile(p) for p in await svc.list(principal)]


@router.post("", response_model=GuardProfileOut, status_code=201)
async def create_profile(body: GuardProfileIn, principal: Principal = Depends(current_principal),
                         svc: ProfilesService = Depends(get_profiles_service),
                         user: UUID | None = Depends(guard_actor_user), idempotency_key: IdempotencyKey = None):
    """Yeni profil izle kipinde başlar (gövdede kip verilmezse). `Idempotency-Key`: aynı anahtar ve gövde ilk profili
    döner."""
    return GuardProfileOut.of_profile(await svc.create(principal, body.name, body.policy.to_policy(), user,
                                                  idempotency_key))


@router.get("/{profile_id}", response_model=GuardProfileOut)
async def get_profile(profile_id: UUID, principal: Principal = Depends(current_principal),
                      svc: ProfilesService = Depends(get_profiles_service)):
    return GuardProfileOut.of_profile(await svc.get(principal, profile_id))


@router.put("/{profile_id}", response_model=GuardProfileOut)
async def update_profile(profile_id: UUID, body: GuardProfileIn, principal: Principal = Depends(current_principal),
                         svc: ProfilesService = Depends(get_profiles_service),
                         user: UUID | None = Depends(guard_actor_user)):
    return GuardProfileOut.of_profile(await svc.update(principal, profile_id, body.name, body.policy.to_policy(), user))


@router.post("/{profile_id}/default", response_model=GuardProfileOut)
async def set_default(profile_id: UUID, principal: Principal = Depends(current_principal),
                      svc: ProfilesService = Depends(get_profiles_service),
                      user: UUID | None = Depends(guard_actor_user)):
    return GuardProfileOut.of_profile(await svc.set_default(principal, profile_id, user))


@router.delete("/{profile_id}", status_code=204)
async def delete_profile(profile_id: UUID, principal: Principal = Depends(current_principal),
                         svc: ProfilesService = Depends(get_profiles_service),
                         user: UUID | None = Depends(guard_actor_user)) -> Response:
    await svc.delete(principal, profile_id, user)
    return Response(status_code=204)
