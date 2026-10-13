"""İç uç belirteci: yalnızca portal-api ve agent-service (servis belirteci, hisar_core.service_token)."""
from hisar_core.service_token import SERVICE_TOKEN_HEADER, require_service_token
from rag_service.config import get_rag_settings

__all__ = ["SERVICE_TOKEN_HEADER", "require_service"]

require_service = require_service_token(lambda: get_rag_settings().rag_service_token)
