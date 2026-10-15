from fastapi import APIRouter, Depends

from apps.portal_api.api.platform.schemas import (
    GuardrailCustomRuleIO,
    GuardrailEntityOut,
    GuardrailFindingOut,
    GuardrailPackOut,
    GuardrailPreviewIn,
    GuardrailPreviewOut,
    GuardrailsIn,
    GuardrailsOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.platform import get_guardrails_service
from hisar_core.identity import Principal
from modules.platform.domain.guardrails import CustomRule, EntityRule, GuardrailSettings, Pack
from modules.platform.services.guardrails import GuardrailsService, GuardrailState

router = APIRouter(prefix="/guardrails")


def _settings_in(body: GuardrailsIn) -> GuardrailSettings:
    return GuardrailSettings(
        enabled=body.enabled, scan_output=body.scan_output, scan_documents=body.scan_documents,
        entities={k: EntityRule(v.enabled, v.action) for k, v in body.entities.items()},
        custom=tuple(CustomRule(c.kind, c.label, c.value, c.action) for c in body.custom))


def _out(state: GuardrailState, pack: Pack) -> GuardrailsOut:
    s = state.settings
    return GuardrailsOut(
        enabled=s.enabled, scan_output=s.scan_output, scan_documents=s.scan_documents,
        entities=[GuardrailEntityOut(slug=e.slug, name=e.name, label=e.label, description=e.description,
                                     default_enabled=e.default_enabled, enabled=s.entities[e.slug].enabled,
                                     action=s.entities[e.slug].action) for e in pack.entities],
        custom=[GuardrailCustomRuleIO(kind=c.kind, label=c.label, value=c.value, action=c.action) for c in s.custom],
        pack=GuardrailPackOut(name=pack.name, version=pack.version, description=pack.description),
        applied_at=state.applied_at, max_rules=state.max_rules)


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
    return GuardrailPreviewOut(text=result.text, blocked_by=result.blocked_by,
                               findings=[GuardrailFindingOut(label=f.label, count=f.count, action=f.action)
                                         for f in result.findings])
