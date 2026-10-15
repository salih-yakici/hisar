from fastapi import APIRouter, Depends, Header, Response

from apps.portal_api.api.platform.schemas import ApiKeyCreatedOut, ApiKeyCreateIn, ApiKeyOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.platform import get_api_keys_service
from hisar_core.identity import Principal
from modules.platform.domain.api_key import ApiKey
from modules.platform.services.api_keys import ApiKeysService

router = APIRouter(prefix="/api-keys")


def _out(k: ApiKey) -> dict:
    return {"id": k.id, "name": k.name, "masked": k.masked, "max_budget": k.max_budget, "rpm_limit": k.rpm_limit,
            "spend": k.spend, "status": "blocked" if k.blocked else "active", "created_at": k.created_at}


@router.get("", response_model=list[ApiKeyOut])
async def list_keys(principal: Principal = Depends(current_principal),
                    svc: ApiKeysService = Depends(get_api_keys_service)):
    return [_out(k) for k in await svc.list(principal)]


@router.post("", response_model=ApiKeyCreatedOut, status_code=201)
async def create(body: ApiKeyCreateIn, principal: Principal = Depends(current_principal),
                 svc: ApiKeysService = Depends(get_api_keys_service),
                 idempotency_key: str | None = Header(default=None, min_length=8, max_length=200)):
    created = await svc.create(principal, body.name, body.max_budget, body.rpm_limit, idempotency_key)
    return {**_out(created.key), "key": created.secret, "replayed": created.replayed}


@router.delete("/{key_id}", status_code=204)
async def delete(key_id: str, principal: Principal = Depends(current_principal),
                 svc: ApiKeysService = Depends(get_api_keys_service)):
    await svc.delete(principal, key_id)
    return Response(status_code=204)
