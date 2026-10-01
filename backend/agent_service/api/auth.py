from fastapi import Depends, Request

from agent_service.dependencies import get_key_verifier
from agent_service.domain.caller import CallerKey
from agent_service.ports import KeyVerifier
from hisar_core.errors import AppError


async def get_caller(request: Request, verifier: KeyVerifier = Depends(get_key_verifier)) -> CallerKey:
    """`Authorization: Bearer sk-...` → doğrulanmış müşteri anahtarı."""
    scheme, _, key = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not key.strip():
        raise AppError("missing_api_key", 401, "Authorization: Bearer <anahtar> gerekli")
    return await verifier.verify(key.strip())
