from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse

from portal_api.config import get_portal_settings
from hisar_core.errors import AppError
from portal_api.api.schemas import LogoutOut, MeOut, SignupOut, TenantOut
from portal_api.api.security import LOGIN_COOKIE, SESSION_COOKIE, client_ip, current_session, session_id
from portal_api.dependencies import get_auth_service, get_me_service
from portal_api.domain.session import SessionData
from portal_api.services.auth_service import AuthService, LoginStart
from portal_api.services.me_service import MeService

router = APIRouter(prefix="/auth")


def _to_idp(start: LoginStart) -> RedirectResponse:
    """Keycloak'a yönlendir ve girişi bu tarayıcıya bağla (yalnızca callback yoluna gönderilir)."""
    s = get_portal_settings()
    response = RedirectResponse(start.authorize_url, 302)
    response.set_cookie(
        LOGIN_COOKIE, start.browser_binding, max_age=s.login_state_ttl_s, httponly=True,
        samesite="lax", secure=s.session_cookie_secure, path="/auth/callback",
    )
    return response


@router.get("/login")
async def login(request: Request, next: str | None = None, auth: AuthService = Depends(get_auth_service)):
    return _to_idp(await auth.begin_login(next, register=False, client_ip=client_ip(request)))


@router.get("/register")
async def register(request: Request, next: str | None = None, auth: AuthService = Depends(get_auth_service)):
    return _to_idp(await auth.begin_login(next, register=True, client_ip=client_ip(request)))


@router.get("/callback")
async def callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    auth: AuthService = Depends(get_auth_service),
):
    if not code or not state:   # Keycloak ?error=... ile döndüğünde de buraya düşer
        raise AppError("invalid_login_state", 400, "Giriş tamamlanamadı; yeniden dene")
    sid, next_path = await auth.complete_login(
        code, state, request.cookies.get(LOGIN_COOKIE), client_ip(request), previous_session=session_id(request),
    )
    s = get_portal_settings()
    response = RedirectResponse(f"{s.portal_url}{next_path}", 302)
    response.set_cookie(
        SESSION_COOKIE, sid, max_age=s.session_ttl_s, httponly=True,
        samesite="lax", secure=s.session_cookie_secure, path="/",
    )
    response.delete_cookie(LOGIN_COOKIE, path="/auth/callback")
    return response


@router.post("/logout", response_model=LogoutOut)
async def logout(request: Request, auth: AuthService = Depends(get_auth_service)):
    response = JSONResponse(LogoutOut(logout_url=await auth.logout(session_id(request))).model_dump())
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.get("/me", response_model=MeOut)
async def me(session: SessionData = Depends(current_session), svc: MeService = Depends(get_me_service)):
    view = await svc.describe(session)
    return MeOut(
        email=view.email,
        email_verified=view.email_verified,
        tenant=TenantOut(**view.tenant.__dict__) if view.tenant else None,
        role=view.role,
        signup=SignupOut(tenant_id=view.signup.tenant_id, slug=view.signup.slug, status=view.signup.status)
        if view.signup else None,
    )
