"""Operatör konsolu › Modeller › Koruma modeli (KS T3 / K2, ANAYASA §7.5 istisnası): yargıç modeli platform geneli,
kayıtlı ve açık bir müşteri sohbet modeli ya da kapalı. Yalnızca platform-operator; her değişiklik
`guard_model_changes`'e operatörün kimliğiyle (`ops:<e-posta>`) eklenir. guard-service yeni seçimi en geç 30 sn
içinde kullanır. Yanıtta servis ve yargıç sağlığı (K3 uyarısı; guard-service durum ucu)."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from apps.ops_api.api.ops import operator_of, platform_operator
from apps.ops_api.wiring.guard import get_guard_model, get_guard_status
from modules.guard.contract import GuardStatus, ServiceStatus
from modules.guard.services.model import GuardModelService, ModelSelection
from modules.platform.domain.session import SessionData

router = APIRouter(prefix="/ops/guard")


class OpsGuardModelIn(BaseModel):
    model: str | None = Field(default=None, min_length=1, max_length=200,
                              description="models.toml anahtarı; null = kapalı")


class OpsGuardChoiceOut(BaseModel):
    key: str
    name: str


class OpsGuardModelChangeOut(BaseModel):
    model: str | None
    changed_at: datetime
    changed_by: str


class OpsGuardHealthOut(BaseModel):
    """K3 uyarısı: `reachable` false → "Koruma servisine ulaşılamıyor"; model seçili ve `judge_healthy` false →
    "Koruma modeli yanıt vermiyor" (son hata zamanı ve nedeni)."""
    reachable: bool
    judge_healthy: bool
    judge_error_at: datetime | None
    judge_error_reason: str | None


class OpsGuardModelOut(BaseModel):
    model: str | None                 # geçerli seçim (anahtar); kapalıysa ya da seçili model artık açık değilse null
    name: str | None                  # dışarıya görünen ad
    choices: list[OpsGuardChoiceOut]
    changes: list[OpsGuardModelChangeOut]
    health: OpsGuardHealthOut

    @classmethod
    def of(cls, s: ModelSelection, h: ServiceStatus) -> OpsGuardModelOut:
        e = h.judge_error
        return cls(model=s.key, name=s.name, choices=[OpsGuardChoiceOut(key=m.key, name=m.name) for m in s.choices],
                   changes=[OpsGuardModelChangeOut(model=c.judge_model, changed_at=c.changed_at,
                                                   changed_by=c.changed_by) for c in s.changes],
                   health=OpsGuardHealthOut(reachable=h.reachable, judge_healthy=h.judge_healthy,
                                            judge_error_at=e.at if e else None,
                                            judge_error_reason=e.reason if e else None))


@router.get("/model", response_model=OpsGuardModelOut)
async def guard_model(_: SessionData = Depends(platform_operator),
                      svc: GuardModelService = Depends(get_guard_model),
                      health: GuardStatus = Depends(get_guard_status)):
    return OpsGuardModelOut.of(await svc.current(), await health.status())


@router.put("/model", response_model=OpsGuardModelOut)
async def set_guard_model(body: OpsGuardModelIn, op: SessionData = Depends(platform_operator),
                          svc: GuardModelService = Depends(get_guard_model),
                          health: GuardStatus = Depends(get_guard_status)):
    """Açık müşteri sohbet modeli değilse 422 `guard_model_not_available`; `null` anlamsal denetimi kapatır (kural
    katmanı sürer, yargıç denetimleri "denetlenmedi" sayılır)."""
    return OpsGuardModelOut.of(await svc.select(body.model, operator_of(op)), await health.status())
