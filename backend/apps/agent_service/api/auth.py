from fastapi import Depends, Request

from apps.agent_service.dependencies import get_caller_service, get_org_token_verifier
from hisar_core.errors import AppError, bind_tenant
from hisar_core.org_token import ORG_TOKEN_HEADER, OrgTokenVerifier, provide_org_token
from modules.harness.domain.caller import CallerKey
from modules.harness.services.caller_service import CallerService


async def get_caller(request: Request, callers: CallerService = Depends(get_caller_service),
                     verifier: OrgTokenVerifier = Depends(get_org_token_verifier)) -> CallerKey:
    """`Authorization: Bearer sk-...` → doğrulanmış ve kiracısı etkin müşteri anahtarı. Etkileşimli portal trafiğinde
    kurum belirteci de zorunlu (SG F2): kişi, gruplar ve izinler ondan; kurumu anahtarın kurumuyla aynı olmalı."""
    scheme, _, key = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not key.strip():
        raise AppError("missing_api_key", 401, "Authorization: Bearer <anahtar> gerekli")
    caller = await callers.authenticate(key.strip())
    if caller.needs_org_token:
        raw = request.headers.get(ORG_TOKEN_HEADER)
        token = await verifier.verify(raw)
        if token.tenant_id != caller.tenant_id:
            raise AppError("invalid_org_token", 401, "Kurum belirteci geçersiz")
        caller = caller.bound(subject=token.subject, groups=token.groups_with(caller.user_groups),
                              permissions=token.permissions, manager=token.manager, raw_token=raw or "")

        async def same() -> str | None:
            return raw
        provide_org_token(same)              # aşağı akış (rag, sandbox) aynı belirteci taşır
    bind_tenant(request, caller.tenant_id)
    return caller
