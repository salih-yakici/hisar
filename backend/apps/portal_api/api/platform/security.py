"""İstek düzeyi kimlik: çerez → oturum → Principal; CSRF başlığı (docs/03 › Oturum ve CSRF)."""
import logging

from fastapi import Depends, Request

from apps.portal_api.api.platform.access_map import ACCESS
from apps.portal_api.config import get_portal_settings
from apps.portal_api.wiring.platform import current_session, get_access_service, get_org_tokens, session_id
from apps.shared.http import cookie_name, csrf_guard
from hisar_core.errors import AppError, bind_tenant
from hisar_core.identity import Principal
from hisar_core.org_token import provide_org_token
from modules.platform.domain.session import SessionData
from modules.platform.services.access import AccessService
from modules.platform.services.org_tokens import OrgTokens

log = logging.getLogger("hisar.portal")
_LOGIN = "hisar_login"      # girişi başlatan tarayıcıya bağlar (security Z1)
# Tarayıcıdan değil Keycloak'tan gelir; imzalı logout_token ile doğrulanır
# Çerezsiz uçlar (ADR-020): kimlik Authorization başlığında (API anahtarı / gömme belirteci), çerez okunmaz
_CSRF_EXEMPT = {"/auth/backchannel-logout", "/v1/embed/sessions", "/embed/v1/chat", "/embed/v1/chat/stream",
                "/voice/agent/org-token",       # voice-agent: servis belirteci + görüşme yetkisi (SG F2)
                "/voice/agent/phone-sessions"}  # voice-agent: yalnızca servis belirteci, çerez okunmaz (TEL T7)
# Önekle çerezsiz uçlar: görev olay tetiği (OT O2) — kimlik imza ya da gizli adres; önek "/" ile biter (segmentsiz
# önek atlatması yok)
_CSRF_EXEMPT_PREFIXES = ("/v1/tasks/",)
require_csrf = csrf_guard(_CSRF_EXEMPT, _CSRF_EXEMPT_PREFIXES)


def login_cookie() -> str:
    return cookie_name(_LOGIN, secure=get_portal_settings().session_cookie_secure)


async def fresh_session(request: Request, session: SessionData = Depends(current_session),
                        tokens: OrgTokens = Depends(get_org_tokens)) -> SessionData:
    """İzinleri güncel oturum: kurum realm'inde en geç 5 dk'da bir Keycloak'tan (SG F2 §10.4; bitmiş oturum 401)."""
    return await tokens.current(session_id(request) or "", session)


async def current_principal(
    request: Request,
    session: SessionData = Depends(fresh_session),
    access: AccessService = Depends(get_access_service),
    tokens: OrgTokens = Depends(get_org_tokens),
) -> Principal:
    sid = session_id(request) or ""
    principal = await access.principal(session)
    bind_tenant(request, principal.tenant_id)
    enforce_access(request, principal)

    async def org_token() -> str | None:          # yalnızca iç servise gidilirse alınır (SG F2)
        return await tokens.for_session(sid, session)
    provide_org_token(org_token)
    return principal


def enforce_access(request: Request, principal: Principal) -> None:
    """Uç düzeyi kapı (YT, ANAYASA §7.18): haritadaki izinlerin hepsi; haritada olmayan uç reddedilir."""
    route = request.scope.get("route")
    key = f"{request.method} {getattr(route, 'path', '')}"
    perms = ACCESS.get(key)
    if perms is None:
        log.error("access.undeclared_route", extra={"route": key})
        raise AppError("forbidden", 403, "Bu işlem için yetkin yok")
    for perm in perms:
        principal.require(perm)

