import hmac

from fastapi import Request

from hisar_core.errors import AppError
from rag_service.config import get_rag_settings

SERVICE_TOKEN_HEADER = "x-hisar-service-token"


async def require_service(request: Request) -> None:
    """Yalnızca iç servisler (portal-api, 1.5'te agent-service). Belirteç tanımsızsa hiçbir çağrı geçmez."""
    expected = get_rag_settings().rag_service_token
    given = request.headers.get(SERVICE_TOKEN_HEADER, "")
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        raise AppError("not_authenticated", 401, "Servis belirteci geçersiz")
