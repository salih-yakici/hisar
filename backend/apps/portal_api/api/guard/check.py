"""Koruma › Dene (KS adım 11): metin girdi ya da çıktı olarak kayıtlı profille ya da kaydedilmemiş taslakla denetlenir.
guard-service'e B3 HTTP (`POST /internal/check`); kurum oturumdan. Metin saklanmaz, loglanmaz, Etkinlik'e sayılmaz
(`Source.TRY`). İzin uç kapısında (`platform.guardrails.manage`, erişim haritası). Servise ulaşılamazsa 503
`guard_service_unavailable`."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from apps.portal_api.api.guard.schemas import GuardCheckIn, GuardCheckOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.guard import get_guard_checks
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from modules.guard.contract import GuardChecks, GuardServiceUnavailableError, Policy, ProfileRef, Source

router = APIRouter(prefix="/guardrails/check")


@router.post("", response_model=GuardCheckOut)
async def check(body: GuardCheckIn, principal: Principal = Depends(current_principal),
                checks: GuardChecks = Depends(get_guard_checks)):
    target: ProfileRef | Policy = body.policy.to_policy() if body.policy is not None \
        else ProfileRef(str(body.profile_id) if body.profile_id else None)
    try:
        result = await checks.check(principal.tenant_id, target, body.side, body.text, Source.TRY)
    except GuardServiceUnavailableError:
        raise AppError("guard_service_unavailable", 503, "Koruma servisine ulaşılamıyor") from None
    return GuardCheckOut.of_result(result)
