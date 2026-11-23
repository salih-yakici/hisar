"""İstek düzeyi kimlik: çerez → oturum → Principal; CSRF başlığı (docs/03 › Oturum ve CSRF)."""
import logging

from fastapi import Depends, Request

from apps.portal_api.api.platform.access_map import ACCESS
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import get_org_tokens, get_session_store
from apps.portal_api.wiring.platform import get_access_service
from hisar_core.errors import AppError, bind_tenant
from hisar_core.headers import CSRF_HEADER
from hisar_core.identity import Principal
from hisar_core.org_token import provide_org_token
from modules.platform.domain.session import SessionData
from modules.platform.ports import SessionStore
from modules.platform.services.access import AccessService
from modules.platform.services.org_tokens import OrgTokens

_SESSION = "hisar_session"
log = logging.getLogger("hisar.portal")
_LOGIN = "hisar_login"      # girişi başlatan tarayıcıya bağlar (security Z1)
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# Tarayıcıdan değil Keycloak'tan gelir; imzalı logout_token ile doğrulanır
# Çerezsiz uçlar (ADR-020): kimlik Authorization başlığında (API anahtarı / gömme belirteci), çerez okunmaz
_CSRF_EXEMPT = {"/auth/backchannel-logout", "/v1/embed/sessions", "/embed/v1/chat", "/embed/v1/chat/stream",
                "/voice/agent/org-token"}       # voice-agent: servis belirteci + görüşme yetkisi (SG F2)
# Önekle çerezsiz uçlar: görev olay tetiği (OT O2) — kimlik imza ya da gizli adres; önek "/" ile biter (segmentsiz
# önek atlatması yok)
_CSRF_EXEMPT_PREFIXES = ("/v1/tasks/",)


def cookie_name(base: str, secure: bool) -> str:  # noqa: FBT001 DZ2 taban (ADR-094)
    """`__Host-` öneki (docs/09 Y7): tarayıcı yalnızca Secure, Path=/ ve Domain'siz çerezi kabul eder; alt alan adı
    çerezi ezemez. Yerelde (http, Secure yok) önek geçersiz olduğundan düz ad."""
    return f"__Host-{base}" if secure else base


def session_cookie() -> str:
    return cookie_name(_SESSION, get_portal_settings().session_cookie_secure)


def login_cookie() -> str:
    return cookie_name(_LOGIN, get_portal_settings().session_cookie_secure)


async def require_csrf(request: Request) -> None:
    """Çapraz kaynak bu başlığı ön kontrolsüz gönderemez; SameSite=Lax ile birlikte yeterli."""
    if request.url.path in _CSRF_EXEMPT or request.url.path.startswith(_CSRF_EXEMPT_PREFIXES):
        return
    if request.method not in _SAFE_METHODS and request.headers.get(CSRF_HEADER) != "1":
        raise AppError("csrf_required", 403, "İstek doğrulama başlığı eksik")


def session_id(request: Request) -> str | None:
    return request.cookies.get(session_cookie())


async def current_session(request: Request, store: SessionStore = Depends(get_session_store)) -> SessionData:
    sid = session_id(request)
    data = await store.get(sid) if sid else None
    if data is None:
        raise AppError("not_authenticated", 401, "Giriş yapman gerekiyor")
    return data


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


def client_ip(request: Request) -> str:
    # Ters proxy arkasında uvicorn --proxy-headers ile gerçek IP gelir (1.9, 08-dagitim)
    return request.client.host if request.client else "unknown"
