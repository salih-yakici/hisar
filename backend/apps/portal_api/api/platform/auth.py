from typing import Literal
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse

from apps.portal_api.api.platform.schemas import FeaturesOut, MeOut, SignupOut, TenantOut
from apps.portal_api.api.platform.security import (
    client_ip,
    current_session,
    login_cookie,
    session_cookie,
    session_id,
)
from apps.portal_api.api.schemas import LogoutOut
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import get_features, get_model_catalog
from apps.portal_api.wiring.platform import get_auth_service, get_me_service
from hisar_core.errors import AppError
from hisar_core.permissions import expand, permissions_for_role
from modules.platform.domain.session import SessionData
from modules.platform.services.login import LoginService, LoginStart
from modules.platform.services.me import MeService

router = APIRouter(prefix="/auth")
_BACKCHANNEL_MAX_BODY = 16_384


def _to_idp(start: LoginStart) -> RedirectResponse:
    """Keycloak'a yönlendir ve girişi bu tarayıcıya bağla (`__Host-` öneki Path=/ ister, Y7)."""
    s = get_portal_settings()
    response = RedirectResponse(start.authorize_url, 302)
    response.set_cookie(
        login_cookie(), start.browser_binding, max_age=s.login_state_ttl_s, httponly=True,
        samesite="lax", secure=s.session_cookie_secure, path="/",
    )
    return response


@router.get("/login")
async def login(request: Request, next: str | None = None, lang: Literal["tr", "en"] = "tr",
                email: str | None = Query(default=None, max_length=254),
                auth: LoginService = Depends(get_auth_service)):
    """`email` verilirse kurum bulunur ve kurumun realm'ine gidilir (YT1); yoksa başvuru realm'i."""
    if email is not None and "@" not in email:
        raise AppError("validation_error", 422, "Geçerli bir e-posta gir")
    return _to_idp(await auth.begin_login(next, client_ip(request), register=False, lang=lang, email=email))


@router.get("/register")
async def register(request: Request, next: str | None = None, lang: Literal["tr", "en"] = "tr",
                   auth: LoginService = Depends(get_auth_service)):
    return _to_idp(await auth.begin_login(next, client_ip(request), register=True, lang=lang))


@router.get("/callback")
async def callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    auth: LoginService = Depends(get_auth_service),
):
    if not code or not state:   # Keycloak ?error=... ile döndüğünde de buraya düşer
        raise AppError("invalid_login_state", 400, "Giriş tamamlanamadı; yeniden dene")
    sid, next_path = await auth.complete_login(
        code, state, request.cookies.get(login_cookie()), client_ip(request), previous_session=session_id(request),
    )
    s = get_portal_settings()
    response = RedirectResponse(f"{s.portal_url}{next_path}", 302)
    response.set_cookie(
        session_cookie(), sid, max_age=s.session_max_s, httponly=True,
        samesite="lax", secure=s.session_cookie_secure, path="/",
    )
    response.delete_cookie(login_cookie(), path="/", secure=s.session_cookie_secure, httponly=True)
    return response


@router.post("/logout", response_model=LogoutOut)
async def logout(request: Request, auth: LoginService = Depends(get_auth_service)):
    response = JSONResponse(LogoutOut(logout_url=await auth.logout(session_id(request))).model_dump())
    response.delete_cookie(session_cookie(), path="/", secure=get_portal_settings().session_cookie_secure,
                           httponly=True)
    return response


@router.post("/backchannel-logout", include_in_schema=False)
async def backchannel_logout(request: Request, auth: LoginService = Depends(get_auth_service)):
    """Keycloak → portal-api (sunucudan sunucuya). CSRF başlığı yok; güven imzalı token'dan.

    Gövde application/x-www-form-urlencoded; tek alan için python-multipart eklenmedi.
    """
    body = bytearray()
    async for chunk in request.stream():      # kimliksiz uç: gövde sınırlı okunur (security Y6)
        body += chunk
        if len(body) > _BACKCHANNEL_MAX_BODY:
            raise AppError("invalid_login_state", 400, "Gövde çok büyük")
    token = parse_qs(body.decode("utf-8", "replace")).get("logout_token", [""])[0]
    if not token:
        raise AppError("invalid_login_state", 400, "logout_token eksik")
    await auth.backchannel_logout(token)
    return Response(status_code=200, headers={"Cache-Control": "no-store"})


@router.get("/me", response_model=MeOut)
async def me(session: SessionData = Depends(current_session), svc: MeService = Depends(get_me_service),
             features: dict[str, bool] = Depends(get_features)):
    view = await svc.describe(session)
    return MeOut(
        email=view.email,
        email_verified=view.email_verified,
        tenant=TenantOut(**view.tenant.__dict__) if view.tenant else None,
        role=view.role,
        permissions=sorted(expand(session.permissions)) if session.realm else sorted(
            permissions_for_role(view.role.value if view.role else None)),
        signup=SignupOut(tenant_id=view.signup.tenant_id, slug=view.signup.slug, status=view.signup.status)
        if view.signup else None,
        features=FeaturesOut(**features),
        currency=get_model_catalog().currency,
    )
