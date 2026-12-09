from dataclasses import asdict

from fastapi import APIRouter, Depends

from apps.portal_api.api.platform.schemas import (
    GuardrailEntityOut,
    GuardrailPreviewIn,
    GuardrailPreviewOut,
    GuardrailsIn,
    GuardrailsOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.platform import get_guardrails_service
from hisar_core.identity import Principal
from modules.guard.contract import CustomRule, EntityRule, Pack
from modules.platform.contract import GuardrailSettings
from modules.platform.services.guardrails import GuardrailsService, GuardrailState

router = APIRouter(prefix="/guardrails")


def _settings_in(body: GuardrailsIn) -> GuardrailSettings:
    return GuardrailSettings(body.enabled, {k: EntityRule(v.enabled, v.action) for k, v in body.entities.items()},
                             tuple(CustomRule(c.kind, c.label, c.value, c.action) for c in body.custom),
                             body.scan_output, body.scan_documents)


def _out(state: GuardrailState, pack: Pack) -> GuardrailsOut:
    """Ayarlar `state.settings`'ten; varlığın açıklaması paketten, açık / eylem kurumun kuralından."""
    s, applied_at, max_rules = state.settings, state.applied_at, state.max_rules
    return GuardrailsOut.of(s, entities=[GuardrailEntityOut.of(e, **asdict(s.entities[e.slug])) for e in pack.entities],
                            pack=pack, applied_at=applied_at, max_rules=max_rules)


@router.get("", response_model=GuardrailsOut)
async def get(principal: Principal = Depends(current_principal),
              svc: GuardrailsService = Depends(get_guardrails_service)):
    return _out(await svc.get(principal), svc.pack)


@router.put("", response_model=GuardrailsOut)
async def save(body: GuardrailsIn, principal: Principal = Depends(current_principal),
               svc: GuardrailsService = Depends(get_guardrails_service)):
    return _out(await svc.save(principal, _settings_in(body), None), svc.pack)


@router.post("/preview", response_model=GuardrailPreviewOut)
async def preview(body: GuardrailPreviewIn, principal: Principal = Depends(current_principal),
                  svc: GuardrailsService = Depends(get_guardrails_service)):
    result = await svc.preview(principal, _settings_in(body.settings), body.text)
    return GuardrailPreviewOut.model_validate(result)
