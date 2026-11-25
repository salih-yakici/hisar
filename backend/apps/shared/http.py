"""Portal-api ve ops-api'nin ortak HTTP parçaları: çerez adı, istemci adresi, CSRF (docs/03 › Oturum ve CSRF)."""
from collections.abc import Awaitable, Callable, Collection

from fastapi import Request

from hisar_core.errors import AppError
from hisar_core.headers import CSRF_HEADER

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def cookie_name(base: str, *, secure: bool) -> str:
    """`__Host-` öneki (docs/09 Y7): tarayıcı yalnızca Secure, Path=/ ve Domain'siz çerezi kabul eder; alt alan adı
    çerezi ezemez. Yerelde (http, Secure yok) önek geçersiz olduğundan düz ad."""
    return f"__Host-{base}" if secure else base


def csrf_guard(exempt: Collection[str], prefixes: tuple[str, ...]) -> Callable[[Request], Awaitable[None]]:
    """CSRF bağımlılığı. Çapraz kaynak bu başlığı ön kontrolsüz gönderemez; SameSite=Lax ile birlikte yeterli.
    `exempt` / `prefixes`: sürecin çerezsiz uçları (kimlik başlıkta ya da imzada); önek "/" ile biter."""
    async def require_csrf(request: Request) -> None:
        if request.url.path in exempt or request.url.path.startswith(prefixes):
            return
        if request.method not in _SAFE_METHODS and request.headers.get(CSRF_HEADER) != "1":
            raise AppError("csrf_required", 403, "İstek doğrulama başlığı eksik")
    return require_csrf


def client_ip(request: Request) -> str:
    # Ters proxy arkasında uvicorn --proxy-headers ile gerçek IP gelir (1.9, 08-dagitim)
    return request.client.host if request.client else "unknown"
