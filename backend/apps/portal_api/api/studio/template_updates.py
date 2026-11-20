"""Şablon güncellemesi (SK adım 5, ADR-080): asistanın şablonunun yeni sürümü — fark, "Taslağa uygula", "Şimdilik
değil". Fark `görür`, uygulama ve "şimdilik değil" `düzenler` kademesiyle (YT3); uygulama taslağı değiştirir, yayın
kurumun kuralıyla ayrı (docs/03 › Asistanlar)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.studio.assistants import assistant_out, definition_out
from apps.portal_api.api.studio.schemas import AssistantOut, TemplateUpdateOut, TemplateVersionIn
from apps.portal_api.wiring.studio import get_assistants_service
from hisar_core.identity import Principal
from modules.studio.contract import AssistantDefinitions

router = APIRouter()


@router.get("/assistants/{assistant_id}/template-update", response_model=TemplateUpdateOut)
async def template_update(assistant_id: UUID, principal: Principal = Depends(current_principal),
                          svc: AssistantDefinitions = Depends(get_assistants_service)):
    u = await svc.template_update(principal, assistant_id)
    return TemplateUpdateOut(template_slug=u.template_slug, template_name=u.template_name,
                             from_version=u.from_version, to_version=u.to_version,
                             current=definition_out(u.current), proposed=definition_out(u.proposed))


@router.post("/assistants/{assistant_id}/template-update", response_model=AssistantOut)
async def apply(assistant_id: UUID, body: TemplateVersionIn, principal: Principal = Depends(current_principal),
                svc: AssistantDefinitions = Depends(get_assistants_service)):
    """Taslağa uygula: şablondan gelen alanlar değişir; bağlantılar, alt asistanlar, kurumun skill'leri,
    koleksiyonlar ve erişim grupları korunur."""
    updated = await svc.apply_template_update(principal, assistant_id, body.version)
    return assistant_out(updated, await svc.templates(principal), principal)


@router.post("/assistants/{assistant_id}/template-update/dismiss", status_code=204)
async def dismiss(assistant_id: UUID, body: TemplateVersionIn, principal: Principal = Depends(current_principal),
                  svc: AssistantDefinitions = Depends(get_assistants_service)):
    await svc.dismiss_template_update(principal, assistant_id, body.version)
    return Response(status_code=204)
