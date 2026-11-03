"""Asistan işlemine dört göz (KK-B): isteyen kartından ikinci onaya gönderir ve durumu izler. Onay / ret Onay
istekleri'nde (`/change-requests`); çalıştırma sohbetin onay kararıyla (agent-service ikinci onayı denetler)."""
from dataclasses import asdict
from uuid import UUID

from fastapi import APIRouter, Depends

from apps.portal_api.api.harness.schemas import SecondApprovalIn, SecondApprovalOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.tasks import get_action_approvals
from hisar_core.identity import Principal
from modules.harness.services.action_approvals import ActionApprovalsService

router = APIRouter(prefix="/actions")


@router.get("/{action_id}/second-approval", response_model=SecondApprovalOut)
async def second_approval(action_id: UUID, principal: Principal = Depends(current_principal),
                          svc: ActionApprovalsService = Depends(get_action_approvals)):
    """Yalnızca işlemi isteyen (başkasının işlemi 404)."""
    return SecondApprovalOut(**asdict(await svc.status(principal, action_id)))


@router.post("/{action_id}/second-approval", response_model=SecondApprovalOut)
async def request_second_approval(action_id: UUID, body: SecondApprovalIn,
                                  principal: Principal = Depends(current_principal),
                                  svc: ActionApprovalsService = Depends(get_action_approvals)):
    """İkinci onaya gönder: Onay istekleri'ne düşer, onaylayabilecek yöneticilere e-posta gider."""
    return SecondApprovalOut(**asdict(await svc.request(principal, action_id, body.note)))
