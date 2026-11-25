from fastapi import APIRouter, Depends, Request

from apps.portal_api.api.platform.schemas import SignupIn, SignupOut
from apps.portal_api.api.platform.security import current_session
from apps.portal_api.wiring.platform import get_signup_service
from apps.shared.http import client_ip
from modules.platform.domain.session import SessionData
from modules.platform.services.signup import SignupService

router = APIRouter(prefix="/signup")


@router.post("", response_model=SignupOut, status_code=201)
async def submit(body: SignupIn, request: Request, session: SessionData = Depends(current_session),
                 svc: SignupService = Depends(get_signup_service)):
    entry = await svc.submit(session, body.company_name, body.slug, client_ip(request))
    return SignupOut.model_validate(entry)


@router.get("", response_model=SignupOut)
async def status(session: SessionData = Depends(current_session), svc: SignupService = Depends(get_signup_service)):
    entry = await svc.status(session)
    return SignupOut.model_validate(entry)
