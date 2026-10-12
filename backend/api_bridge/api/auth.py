import hmac
from uuid import UUID

from fastapi import Request

from api_bridge.config import get_bridge_settings
from hisar_core.api_tools import bridge_token
from hisar_core.errors import AppError

SERVICE_TOKEN_HEADER = "x-hisar-service-token"


def check_connection_token(request: Request, tenant_id: UUID, connection_id: UUID) -> None:
    """LiteLLM'in bağlantı başına taşıdığı belirteç (`Authorization: Bearer`): ortak sırdan yeniden hesaplanır."""
    secret = get_bridge_settings().api_bridge_secret
    given = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not secret or not hmac.compare_digest(given.encode(), bridge_token(secret, tenant_id, connection_id).encode()):
        raise AppError("not_authenticated", 401, "Köprü belirteci geçersiz")


async def require_service(request: Request) -> None:
    """Yalnızca portal-api (spec indirme, bağlantıyı deneme)."""
    secret = get_bridge_settings().api_bridge_secret
    given = request.headers.get(SERVICE_TOKEN_HEADER, "")
    if not secret or not hmac.compare_digest(given.encode(), secret.encode()):
        raise AppError("not_authenticated", 401, "Servis belirteci geçersiz")
