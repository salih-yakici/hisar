"""Dört göz (ADR-052): değişiklik istekleri ve bayrak açıkken işlemlerin 202 yanıtı."""
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from apps.portal_api.api.platform.change_schemas import (
    ChangeActionOut,
    ChangeDecisionIn,
    ChangeItemOut,
    ChangeRequestOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.platform import get_change_requests_service
from hisar_core.identity import Principal
from modules.platform.contract import ChangeKind, ChangeRequest, PendingApproval
from modules.platform.services.change_requests import ChangeRequestsService

log = logging.getLogger("hisar.change_requests")
router = APIRouter(prefix="/change-requests")


def change_out(r: ChangeRequest, me: str | None = None) -> ChangeRequestOut:
    return ChangeRequestOut(id=r.id, kind=r.kind, target=r.target_ref, target_label=r.target_label,
                            summary=[ChangeItemOut(**c) for c in r.summary], note=r.note,
                            requested_by=r.requested_by, requester_email=r.requester_email,
                            status=r.status, decided_by=r.decided_by, decision_note=r.decision_note,
                            created_at=r.created_at, decided_at=r.decided_at, expires_at=r.expires_at,
                            mine=me is not None and r.requested_by == me, action=_action(r))


def _action(r: ChangeRequest) -> ChangeActionOut | None:
    if r.kind != ChangeKind.AGENT_ACTION:
        return None
    p = r.payload or {}
    return ChangeActionOut(assistant=str(p.get("assistant") or ""), connection=str(p.get("connection") or ""),
                           connection_name=str(p.get("connection_name") or p.get("connection") or ""),
                           catalog=p.get("catalog"), tool=str(p.get("tool") or ""),
                           arguments=p["arguments"] if isinstance(p.get("arguments"), dict) else {})


async def pending_approval_handler(request: Request, exc: Exception) -> JSONResponse:
    """Bayrak açık: işlem uygulanmadı, istek kaydedildi (202). Diğer yöneticilerin içeriksiz e-postası istekle aynı
    transaction'da kuyruğa girdi (H17)."""
    assert isinstance(exc, PendingApproval)
    out = change_out(exc.request, exc.request.requested_by)
    return JSONResponse({"change_request": out.model_dump(mode="json")}, status_code=202)


@router.get("", response_model=list[ChangeRequestOut])
async def list_requests(pending: bool = True, principal: Principal = Depends(current_principal),  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
                        svc: ChangeRequestsService = Depends(get_change_requests_service)):
    return [change_out(r, principal.subject) for r in await svc.list(principal, pending)]


@router.get("/{request_id}", response_model=ChangeRequestOut)
async def get_request(request_id: UUID, principal: Principal = Depends(current_principal),
                      svc: ChangeRequestsService = Depends(get_change_requests_service)):
    return change_out(await svc.get(principal, request_id), principal.subject)


@router.post("/{request_id}/approve", response_model=ChangeRequestOut)
async def approve(request_id: UUID, principal: Principal = Depends(current_principal),
                  svc: ChangeRequestsService = Depends(get_change_requests_service)):
    """Onay: işlem istekteki hâlle uygulanır; isteyen onaylayamaz; hedef değiştiyse `change_request_stale`."""
    return change_out(await svc.approve(principal, request_id), principal.subject)


@router.post("/{request_id}/reject", response_model=ChangeRequestOut)
async def reject(request_id: UUID, body: ChangeDecisionIn, principal: Principal = Depends(current_principal),
                 svc: ChangeRequestsService = Depends(get_change_requests_service)):
    return change_out(await svc.reject(principal, request_id, body.note), principal.subject)


@router.post("/{request_id}/withdraw", response_model=ChangeRequestOut)
async def withdraw(request_id: UUID, principal: Principal = Depends(current_principal),
                   svc: ChangeRequestsService = Depends(get_change_requests_service)):
    return change_out(await svc.withdraw(principal, request_id), principal.subject)
