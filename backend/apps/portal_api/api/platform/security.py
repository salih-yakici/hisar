"""İstek düzeyi kimlik: çerez → oturum → Principal; CSRF başlığı (docs/03 › Oturum ve CSRF)."""
from fastapi import Depends, Request

from apps.portal_api.dependencies import get_session_store
from apps.portal_api.wiring.platform import get_access_service
from hisar_core.errors import AppError, bind_tenant
from hisar_core.identity import Principal
from modules.platform.domain.session import SessionData
from modules.platform.ports import SessionStore
from modules.platform.services.access import AccessService

SESSION_COOKIE = "hisar_session"
LOGIN_COOKIE = "hisar_login"      # girişi başlatan tarayıcıya bağlar (security Z1)
CSRF_HEADER = "x-hisar-csrf"
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# Tarayıcıdan değil Keycloak'tan gelir; imzalı logout_token ile doğrulanır
# Çerezsiz uçlar (ADR-020): kimlik Authorization başlığında (API anahtarı / gömme belirteci), çerez okunmaz
_CSRF_EXEMPT = {"/auth/backchannel-logout", "/v1/embed/sessions", "/embed/v1/chat", "/embed/v1/chat/stream"}
# Önekle çerezsiz uçlar: görev olay tetiği (OT O2) — kimlik imza ya da gizli adres; önek "/" ile biter (segmentsiz
# önek atlatması yok)
_CSRF_EXEMPT_PREFIXES = ("/v1/tasks/",)


async def require_csrf(request: Request) -> None:
    """Çapraz kaynak bu başlığı ön kontrolsüz gönderemez; SameSite=Lax ile birlikte yeterli."""
    if request.url.path in _CSRF_EXEMPT or request.url.path.startswith(_CSRF_EXEMPT_PREFIXES):
        return
    if request.method not in _SAFE_METHODS and request.headers.get(CSRF_HEADER) != "1":
        raise AppError("csrf_required", 403, "İstek doğrulama başlığı eksik")


def session_id(request: Request) -> str | None:
    return request.cookies.get(SESSION_COOKIE)


async def current_session(request: Request, store: SessionStore = Depends(get_session_store)) -> SessionData:
    sid = session_id(request)
    data = await store.get(sid) if sid else None
    if data is None:
        raise AppError("not_authenticated", 401, "Giriş yapman gerekiyor")
    return data


async def current_principal(
    request: Request,
    session: SessionData = Depends(current_session),
    access: AccessService = Depends(get_access_service),
) -> Principal:
    principal = await access.principal(session)
    bind_tenant(request, principal.tenant_id)
    return principal


def client_ip(request: Request) -> str:
    # Ters proxy arkasında uvicorn --proxy-headers ile gerçek IP gelir (1.9, 08-dagitim)
    return request.client.host if request.client else "unknown"
