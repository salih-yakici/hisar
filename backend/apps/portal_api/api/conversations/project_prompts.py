"""Projenin hazır prompt'ları (PPY, ADR-110 Ek 1): listele, ekle, değiştir, sil. Okumak görüntüleme,
yazmak düzenleme yetkisi ister; projeye erişimi olmayan (kurum yöneticisi dahil) 404 `project_not_found`, kurumda
projeler kapalıysa 403."""
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.conversations.schemas import ProjectPromptIn, ProjectPromptOut, ProjectPromptPatchIn
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.conversations import get_project_prompt_service
from hisar_core.identity import Principal
from modules.conversations.contract import ProjectPrompts

router = APIRouter(prefix="/projects/{project_id}/prompts")


@router.get("", response_model=list[ProjectPromptOut])
async def list_project_prompts(project_id: UUID, principal: Principal = Depends(current_principal),
                               svc: ProjectPrompts = Depends(get_project_prompt_service)):
    """Eklenme sırasıyla."""
    return [ProjectPromptOut.of(p) for p in await svc.list(principal, project_id)]


@router.post("", response_model=ProjectPromptOut, status_code=201)
async def create_project_prompt(project_id: UUID, body: ProjectPromptIn,
                                principal: Principal = Depends(current_principal),
                                svc: ProjectPrompts = Depends(get_project_prompt_service)):
    """Metin kayıtta koruma denetiminden geçmez; iletiyle gönderilince denetlenir."""
    return ProjectPromptOut.of(await svc.create(principal, project_id, body.name, body.body))


@router.patch("/{prompt_id}", response_model=ProjectPromptOut)
async def update_project_prompt(project_id: UUID, prompt_id: UUID, body: ProjectPromptPatchIn,
                                principal: Principal = Depends(current_principal),
                                svc: ProjectPrompts = Depends(get_project_prompt_service)):
    return ProjectPromptOut.of(await svc.update(principal, project_id, prompt_id, **body.model_dump()))


@router.delete("/{prompt_id}", status_code=204)
async def delete_project_prompt(project_id: UUID, prompt_id: UUID, principal: Principal = Depends(current_principal),
                                svc: ProjectPrompts = Depends(get_project_prompt_service)):
    await svc.delete(principal, project_id, prompt_id)
    return Response(status_code=204)
