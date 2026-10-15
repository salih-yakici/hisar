from fastapi import Depends, Request

from apps.agent_service.dependencies import get_caller_service
from apps.agent_service.domain.caller import CallerKey
from apps.agent_service.services.caller_service import CallerService
from hisar_core.errors import AppError, bind_tenant


async def get_caller(request: Request, callers: CallerService = Depends(get_caller_service)) -> CallerKey:
    """`Authorization: Bearer sk-...` → doğrulanmış ve kiracısı etkin müşteri anahtarı."""
    scheme, _, key = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not key.strip():
        raise AppError("missing_api_key", 401, "Authorization: Bearer <anahtar> gerekli")
    caller = await callers.authenticate(key.strip())
    bind_tenant(request, caller.tenant_id)
    return caller
