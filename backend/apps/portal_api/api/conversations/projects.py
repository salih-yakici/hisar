"""Kişisel projeler (KPA, ADR-110): kullanıcının kendi projeleri — listele, aç, değiştir, sil. Yalnızca sahibi görür
(kurum yöneticisi dahil başkası 404); kurumda kapalıysa 403 `projects_disabled`. Proje sohbeti genel sohbet ucunda."""
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.conversations.schemas import ProjectIn, ProjectOut, ProjectPatchIn
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.conversations import get_project_service
from hisar_core.http import IdempotencyKey
from hisar_core.identity import Principal
from modules.conversations.contract import Projects

router = APIRouter(prefix="/projects")


@router.get("", response_model=list[ProjectOut])
async def list_projects(principal: Principal = Depends(current_principal),
                        svc: Projects = Depends(get_project_service)):
    """Kendi projelerin, en son güncellenen önce."""
    return [ProjectOut.model_validate(p) for p in await svc.list(principal)]


@router.post("", response_model=ProjectOut, status_code=201)
async def create_project(body: ProjectIn, principal: Principal = Depends(current_principal),
                         svc: Projects = Depends(get_project_service), idempotency_key: IdempotencyKey = None):
    """Talimat kayıtta kurumun koruma kurallarıyla denetlenir (engel `content_blocked`). `Idempotency-Key`: aynı
    anahtar ve gövdeyle tekrar yeni proje açmaz, ilkini döner."""
    return ProjectOut.model_validate(await svc.create(principal, body.name, body.instructions, idempotency_key))


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(project_id: UUID, principal: Principal = Depends(current_principal),
                      svc: Projects = Depends(get_project_service)):
    return ProjectOut.model_validate(await svc.get(principal, project_id))


@router.patch("/{project_id}", response_model=ProjectOut)
async def update_project(project_id: UUID, body: ProjectPatchIn, principal: Principal = Depends(current_principal),
                         svc: Projects = Depends(get_project_service)):
    """Değişen talimat yeniden denetlenir; yalnızca ad değişikliği denetlenmez."""
    return ProjectOut.model_validate(await svc.update(principal, project_id, **body.model_dump()))


@router.delete("/{project_id}", status_code=204)
async def delete_project(project_id: UUID, principal: Principal = Depends(current_principal),
                         svc: Projects = Depends(get_project_service)):
    """Proje ve sohbetleri silinir (geri alınamaz)."""
    await svc.delete(principal, project_id)
    return Response(status_code=204)
