import hmac
from uuid import UUID

from fastapi import Request

from api_bridge.config import get_bridge_settings
from hisar_core.api_tools import bridge_token
from hisar_core.errors import AppError
from hisar_core.service_token import SERVICE_TOKEN_HEADER, require_service_token

__all__ = ["SERVICE_TOKEN_HEADER", "check_connection_token", "require_service"]


def check_connection_token(request: Request, tenant_id: UUID, connection_id: UUID) -> None:
    """LiteLLM'in bağlantı başına taşıdığı belirteç (`Authorization: Bearer`): ortak sırdan yeniden hesaplanır."""
    secret = get_bridge_settings().api_bridge_secret
    given = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not secret or not hmac.compare_digest(given.encode(), bridge_token(secret, tenant_id, connection_id).encode()):
        raise AppError("not_authenticated", 401, "Köprü belirteci geçersiz")


# Yalnızca portal-api (spec indirme, bağlantıyı deneme); servis belirteci köprünün ortak sırrı
require_service = require_service_token(lambda: get_bridge_settings().api_bridge_secret)
