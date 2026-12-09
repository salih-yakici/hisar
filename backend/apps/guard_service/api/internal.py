"""guard-service iç uçları (KS, B3; iç ağ, çağıran başına servis belirteci SG F1.4):

- `POST /internal/check`: portal-api Dene'si (kaydedilmemiş taslak da). Yalnızca portal-api; kurum gövdede — portal-api
  kanıttan (oturum) okuyup iletir, başka çağıran bu ucu kullanamaz. Metin saklanmaz, loglanmaz, sayılmaz (`try`).
- `GET /internal/rules`: agent-service / runs-worker araç argümanı maskesi için etkin kural kümesi. Kurum, profil ve
  anlamsal anahtar çağıranın kasada imzalı koruma belirtecinden (imzalayan çağıranın kendi anahtarı; sorgu parametresi
  yok); yanıt loglanmaz (ADR-019 madde 5).
- `GET /internal/status`: portal-api ve ops-api; seçili yargıç modeli ve sağlığı (K3 uyarısı). Metin yok.
- `GET /health`.
"""
from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict

from hisar_core.errors import AppError
from hisar_core.headers import GUARD_TOKEN_HEADER
from hisar_core.service_token import require_service_token
from modules.guard.contract import GUARD_TOKEN_SIGNERS, Policy, ProfileRef, Side, Source
from modules.guard.domain.policy import policy_from_json
from modules.guard.domain.wire import result_to_json, snapshot_to_json, status_to_json
from modules.guard.services.checks import ChecksService
from modules.guard.services.gateway import selection
from modules.guard.services.rules import RulesService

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


def get_rules(request: Request) -> RulesService:
    return request.app.state.services.rules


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


@router.get("/internal/rules", dependencies=[Depends(require_service)])
async def internal_rules(request: Request, svc: RulesService = Depends(get_rules)) -> dict[str, object]:
    signer = GUARD_TOKEN_SIGNERS.get(_caller(request))
    verified = request.app.state.services.verifier.verify_claims(request.headers.get(GUARD_TOKEN_HEADER), signer) \
        if signer else None
    if verified is None:
        raise AppError("not_authenticated", 401, "Koruma belirteci geçersiz")
    tenant, claims = verified
    profile, semantic = selection(claims)
    return snapshot_to_json(await svc.rules(tenant, profile, semantic=semantic))


@router.get("/internal/status", dependencies=[Depends(require_service)])
async def internal_status(request: Request) -> dict[str, object]:
    if _caller(request) not in STATUS_CALLERS:
        raise AppError("not_authenticated", 401, "Bu uç yalnızca portal-api ve ops-api'ye açık")
    return status_to_json(await request.app.state.services.status.status())
