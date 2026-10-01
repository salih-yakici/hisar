from fastapi import Depends, Request

from agent_service.dependencies import get_caller_service
from agent_service.domain.caller import CallerKey
from agent_service.services.caller_service import CallerService
from hisar_core.errors import AppError


async def get_caller(request: Request, callers: CallerService = Depends(get_caller_service)) -> CallerKey:
    """`Authorization: Bearer sk-...` → doğrulanmış ve kiracısı etkin müşteri anahtarı."""
    scheme, _, key = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not key.strip():
        raise AppError("missing_api_key", 401, "Authorization: Bearer <anahtar> gerekli")
    return await callers.authenticate(key.strip())
