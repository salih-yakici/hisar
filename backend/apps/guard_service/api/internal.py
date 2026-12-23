"""guard-service iç uçları (KS, B3; iç ağ, çağıran başına servis belirteci SG F1.4):

- `POST /internal/check`: yalnızca portal-api; kurum gövdede — portal-api kanıttan (oturum) okuyup iletir, başka
  çağıran bu ucu kullanamaz. Kaynak `PORTAL_SOURCES`: Dene `try` (kaydedilmemiş taslak da; sayılmaz) ve proje talimatı
  kaydı `gateway` (KPT; yalnız kayıtlı ya da varsayılan profille, taslak 422; Etkinlik'e sayılır; `judge_scope = full`
  metnin tamamını yargılatır, PPY, `try` ile 422). `api` portaldan 422
  (dış API süreç içinde koşar). Metin saklanmaz, loglanmaz; sayımda yalnızca etiket ve sayı.
- `GET /internal/status`: portal-api ve ops-api; seçili yargıç modeli ve sağlığı (K3 uyarısı). Metin yok.
- `POST /internal/mask`: yalnızca agent-service ve runs-worker (WA, ADR-107); web araması sorgusu dışarı gitmeden
  kurumun saklama maskesiyle (varsayılan profil ∪ taban, MASKE kipi) maskelenir. Kurum gövdede — çağıran koşunun
  kanıtından okur. Metin saklanmaz, loglanmaz, sayılmaz (`guard_activity` yok). Hata olursa maskesiz metin dönmez:
  çağıran aramayı yapmaz (fail-closed).
- `GET /health`.
"""
from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field

from hisar_core.errors import AppError
from hisar_core.service_token import require_service_token
from modules.guard.contract import JudgeScope, Policy, ProfileRef, Side, Source
from modules.guard.domain.policy import policy_from_json
from modules.guard.domain.wire import result_to_json, status_to_json
from modules.guard.services.checks import ChecksService

router = APIRouter()
PORTAL = "portal-api"
STATUS_CALLERS = frozenset({PORTAL, "ops-api"})
MASK_CALLERS = frozenset({"agent-service", "runs-worker"})
PORTAL_SOURCES = frozenset({Source.TRY, Source.GATEWAY})     # Dene (sayılmaz), proje talimatı (sayılır, KPT)
MASK_MAX_CHARS = 400            # WA: maskelenen sorgu (Brave arama sorgusu en çok 400 karakter); aşan istek 422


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
    judge_scope: JudgeScope = JudgeScope.EXCERPT


class MaskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tenant_id: UUID
    text: str = Field(min_length=1, max_length=MASK_MAX_CHARS)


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
    if body.source not in PORTAL_SOURCES:          # dış API süreç içinde koşar; portaldan değil
        raise AppError("validation_error", 422, "Kaynak yalnızca try ya da gateway olabilir")
    if body.source == Source.GATEWAY and body.policy is not None:       # taslak yalnız Dene'nin (security KPT şart 1)
        raise AppError("validation_error", 422, "Taslak politika yalnızca try ile denetlenir")
    if body.judge_scope == JudgeScope.FULL and body.source != Source.GATEWAY:       # Dene'nin çağrı sayısı değişmez
        raise AppError("validation_error", 422, "Metnin tamamı yalnızca gateway ile yargılanır")
    target: ProfileRef | Policy = policy_from_json(body.policy) if body.policy is not None else ProfileRef(body.profile)
    return result_to_json(await svc.check(body.tenant_id, target, body.side, body.text, body.source, body.judge_scope))


@router.get("/internal/status", dependencies=[Depends(require_service)])
async def internal_status(request: Request) -> dict[str, object]:
    if _caller(request) not in STATUS_CALLERS:
        raise AppError("not_authenticated", 401, "Bu uç yalnızca portal-api ve ops-api'ye açık")
    return status_to_json(await request.app.state.services.status.status())


@router.post("/internal/mask", dependencies=[Depends(require_service)])
async def internal_mask(body: MaskIn, request: Request) -> dict[str, str]:
    if _caller(request) not in MASK_CALLERS:
        raise AppError("not_authenticated", 401, "Bu uç yalnızca agent-service ve runs-worker'a açık")
    mask = await request.app.state.services.masking.masker(body.tenant_id)
    return {"text": mask(body.text, MASK_MAX_CHARS)}
