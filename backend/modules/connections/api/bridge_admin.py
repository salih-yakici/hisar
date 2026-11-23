"""Portal-api'nin köprü uçları (servis belirteciyle): spec indirme ve bağlantıyı deneme — ikisi de çıkış vekilinden."""
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from modules.connections.api.bridge_deps import get_bridge_service, require_service
from modules.connections.services.bridge import BridgeService

router = APIRouter(dependencies=[Depends(require_service)])


class SpecFetchIn(BaseModel):
    url: str = Field(min_length=8, max_length=500)


class TryIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    arguments: dict[str, Any] = Field(default_factory=dict)


@router.post("/spec/fetch")
async def fetch_spec(body: SpecFetchIn, request: Request, svc: BridgeService = Depends(get_bridge_service)):
    return {"text": await svc.fetch_spec(body.url, request.app.state.spec_fetch_max_bytes)}


@router.post("/t/{tenant_id}/c/{connection_id}/try")
async def try_operation(tenant_id: UUID, connection_id: UUID, body: TryIn,
                        svc: BridgeService = Depends(get_bridge_service)):
    text, error = await svc.call(tenant_id, connection_id, body.name, body.arguments)
    return {"text": text, "is_error": error}
