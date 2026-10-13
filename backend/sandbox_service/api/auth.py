"""İç uç belirteci: yalnızca agent-service (sandbox ağı; servis belirteci, hisar_core.service_token)."""
from hisar_core.service_token import SERVICE_TOKEN_HEADER, require_service_token
from sandbox_service.config import get_sandbox_settings

__all__ = ["SERVICE_TOKEN_HEADER", "require_service"]

require_service = require_service_token(lambda: get_sandbox_settings().sandbox_service_token)
