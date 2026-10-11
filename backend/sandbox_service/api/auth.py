import hmac

from fastapi import Request

from hisar_core.errors import AppError
from sandbox_service.config import get_sandbox_settings

SERVICE_TOKEN_HEADER = "x-hisar-service-token"


async def require_service(request: Request) -> None:
    """Yalnızca agent-service (sandbox ağı). Belirteç tanımsızsa hiçbir çağrı geçmez."""
    expected = get_sandbox_settings().sandbox_service_token
    given = request.headers.get(SERVICE_TOKEN_HEADER, "")
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        raise AppError("not_authenticated", 401, "Servis belirteci geçersiz")
