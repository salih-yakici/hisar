"""Proje paylaşımı uçları (PPY, ADR-110 Ek 1): başkalarının projeleri, paylaşım listesi (yalnızca sahip), ayrılma ve
kişi araması. Paylaşım kurumda kapalıysa hepsi 403 `project_sharing_disabled`. Sabit yollar `/projects/{id}`'den
önce."""
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.conversations.project_schemas import (
    ProjectSharesIn,
    ProjectSharesOut,
    ShareCandidatesIn,
    ShareCandidatesOut,
    SharedProjectsOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.conversations import get_project_share_service
from hisar_core.identity import Principal
from modules.conversations.contract import ProjectShares, SharedScope

router = APIRouter(prefix="/projects")


@router.get("/shared", response_model=SharedProjectsOut)
async def shared_projects(scope: SharedScope, principal: Principal = Depends(current_principal),
                          svc: ProjectShares = Depends(get_project_share_service)):
    """`shared`: sana ya da grubuna paylaşılanlar; `org`: bütün kuruma açılanlar. Kendi projelerin yok."""
    return SharedProjectsOut.of(await svc.shared(principal, scope))


@router.post("/share-candidates", response_model=ShareCandidatesOut)
async def share_candidates(body: ShareCandidatesIn, principal: Principal = Depends(current_principal),
                           svc: ProjectShares = Depends(get_project_share_service)):
    """En çok 10 kişi (e-postanın `@` öncesi) ve 10 grup; rol ve izin dönmez. Kişi başına hız sınırlı."""
    return ShareCandidatesOut.found(await svc.candidates(principal, body.query))


@router.get("/{project_id}/shares", response_model=ProjectSharesOut)
async def list_project_shares(project_id: UUID, principal: Principal = Depends(current_principal),
                              svc: ProjectShares = Depends(get_project_share_service)):
    return ProjectSharesOut.listed(await svc.list(principal, project_id))


@router.put("/{project_id}/shares", response_model=ProjectSharesOut)
async def replace_project_shares(project_id: UUID, body: ProjectSharesIn,
                                 principal: Principal = Depends(current_principal),
                                 svc: ProjectShares = Depends(get_project_share_service)):
    """Listenin tamamını yazar; `version` güncel değilse 409. Bütün kuruma açmak ayrı izin ister."""
    return ProjectSharesOut.listed(await svc.replace(principal, project_id, body.version, body.shares()))


@router.delete("/{project_id}/shares/me", status_code=204)
async def leave_project(project_id: UUID, principal: Principal = Depends(current_principal),
                        svc: ProjectShares = Depends(get_project_share_service)):
    """Sana doğrudan verilen paylaşımı bırakır; grubunla gelen erişim sürer."""
    await svc.leave(principal, project_id)
    return Response(status_code=204)
