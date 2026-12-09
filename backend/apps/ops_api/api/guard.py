"""Operatör konsolu › Modeller › Koruma modeli (KS T3 / K2, ANAYASA §7.5 istisnası): yargıç modeli platform geneli,
kayıtlı ve açık bir müşteri sohbet modeli ya da kapalı. Yalnızca platform-operator; her değişiklik
`guard_model_changes`'e operatörün kimliğiyle (`ops:<e-posta>`) eklenir. guard-service yeni seçimi en geç 30 sn
içinde kullanır."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from apps.ops_api.api.ops import operator_of, platform_operator
from apps.ops_api.wiring.guard import get_guard_model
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


class OpsGuardModelOut(BaseModel):
    model: str | None                 # geçerli seçim (anahtar); kapalıysa ya da seçili model artık açık değilse null
    name: str | None                  # dışarıya görünen ad
    choices: list[OpsGuardChoiceOut]
    changes: list[OpsGuardModelChangeOut]

    @classmethod
    def of(cls, s: ModelSelection) -> OpsGuardModelOut:
        return cls(model=s.key, name=s.name, choices=[OpsGuardChoiceOut(key=m.key, name=m.name) for m in s.choices],
                   changes=[OpsGuardModelChangeOut(model=c.judge_model, changed_at=c.changed_at,
                                                   changed_by=c.changed_by) for c in s.changes])


@router.get("/model", response_model=OpsGuardModelOut)
async def guard_model(_: SessionData = Depends(platform_operator),
                      svc: GuardModelService = Depends(get_guard_model)):
    return OpsGuardModelOut.of(await svc.current())


@router.put("/model", response_model=OpsGuardModelOut)
async def set_guard_model(body: OpsGuardModelIn, op: SessionData = Depends(platform_operator),
                          svc: GuardModelService = Depends(get_guard_model)):
    """Açık müşteri sohbet modeli değilse 422 `guard_model_not_available`; `null` anlamsal denetimi kapatır (kural
    katmanı sürer, yargıç denetimleri "denetlenmedi" sayılır)."""
    return OpsGuardModelOut.of(await svc.select(body.model, operator_of(op)))
