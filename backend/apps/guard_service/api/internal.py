"""guard-service iç uçları (KS, B3; iç ağ, çağıran başına servis belirteci SG F1.4):

- `POST /internal/check`: portal-api Dene'si (kaydedilmemiş taslak da). Yalnızca portal-api; kurum gövdede — portal-api
  kanıttan (oturum) okuyup iletir, başka çağıran bu ucu kullanamaz. Metin saklanmaz, loglanmaz, sayılmaz (`try`).
- `GET /internal/status`: portal-api ve ops-api; seçili yargıç modeli ve sağlığı (K3 uyarısı). Metin yok.
- `GET /health`.
"""
from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict

from hisar_core.errors import AppError
from hisar_core.service_token import require_service_token
from modules.guard.contract import Policy, ProfileRef, Side, Source
from modules.guard.domain.policy import policy_from_json
from modules.guard.domain.wire import result_to_json, status_to_json
from modules.guard.services.checks import ChecksService

router = APIRouter()
PORTAL = "portal-api"
STATUS_CALLERS = frozenset({PORTAL, "ops-api"})


async def require_service(request: Request) -> None:
    await require_service_token(lambda: request.app.state.service_tokens)(request)


def _caller(request: Request) -> str:
    return str(getattr(request.state, "service_caller", ""))


class CheckIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tenant_id: UUID
    side: Side
    text: str
    source: Source = Source.TRY
    profile: str | None = None
    policy: dict[str, Any] | None = None


def get_checks(request: Request) -> ChecksService:
    return request.app.state.services.checks


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/internal/check", dependencies=[Depends(require_service)])
async def internal_check(body: CheckIn, request: Request,
                         svc: ChecksService = Depends(get_checks)) -> dict[str, object]:
    if _caller(request) != PORTAL:
        raise AppError("not_authenticated", 401, "Bu uç yalnızca portal-api'ye açık")
    if body.source != Source.TRY:                  # dış API süreç içinde koşar; portal yalnızca Dene (sayılmaz)
        raise AppError("validation_error", 422, "Kaynak yalnızca try olabilir")
    target: ProfileRef | Policy = policy_from_json(body.policy) if body.policy is not None else ProfileRef(body.profile)
    return result_to_json(await svc.check(body.tenant_id, target, body.side, body.text, body.source))


@router.get("/internal/status", dependencies=[Depends(require_service)])
async def internal_status(request: Request) -> dict[str, object]:
    if _caller(request) not in STATUS_CALLERS:
        raise AppError("not_authenticated", 401, "Bu uç yalnızca portal-api ve ops-api'ye açık")
    return status_to_json(await request.app.state.services.status.status())
