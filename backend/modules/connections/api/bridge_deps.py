"""api-bridge uçlarının bağımlılıkları (ADR-051): köprü servisi ve ortak sır sürecin bileşiminden (`app.state`)."""
import hmac
from uuid import UUID

from fastapi import Request

from hisar_core.errors import AppError
from hisar_core.service_token import require_service_token
from modules.connections.domain.api_tools import bridge_token
from modules.connections.services.bridge import BridgeService


def get_bridge_service(request: Request) -> BridgeService:
    return request.app.state.bridge


def check_connection_token(request: Request, tenant_id: UUID, connection_id: UUID) -> None:
    """LiteLLM'in bağlantı başına taşıdığı belirteç (`Authorization: Bearer`): ortak sırdan yeniden hesaplanır."""
    secret = request.app.state.bridge_secret
    given = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not secret or not hmac.compare_digest(given.encode(), bridge_token(secret, tenant_id, connection_id).encode()):
        raise AppError("not_authenticated", 401, "Köprü belirteci geçersiz")


async def require_service(request: Request) -> None:
    """Yalnızca portal-api (spec indirme, bağlantıyı deneme); kendi servis belirteciyle (SG F1.4), bağlantı
    belirteçlerinin türetme anahtarıyla değil."""
    await require_service_token(lambda: request.app.state.service_tokens)(request)
