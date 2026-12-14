"""Koruma durumu (KS K3, Koruma sayfası › uyarı şeridi; ops koruma modeli kartı).

- `ServiceStatusReporter` (guard-service, `GET /internal/status`): seçili yargıç modelinin adı ve sağlığı (son alarm
  nedenli hata `JUDGE_ERROR_WINDOW_S` içinde mi).
- `GuardStatusService` (portal-api, `GET /guardrails/status`): servis durumu (B3 HTTP; ulaşılamazsa uyarı), tabanın
  zorladığı anlamsal kategoriler (asistan anahtarı kilidi), kategori ve paket kataloğu, kurumun kısıtları, kurum
  anahtarı "Korumayı tamamen kapat" (`protection_off`, KYR; Koruma sayfası ve asistan koruma alanı uyarısı).
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime

from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.guard.contract import JUDGE_ERROR_WINDOW_S, Category, GuardStatus, Pack, ServiceStatus
from modules.guard.domain.floor import floor_semantic
from modules.guard.domain.policy import EMPTY_FLOOR, floor_from_json
from modules.guard.ports import GuardScope, JudgeHealth

Clock = Callable[[], datetime]
STATUS_LIMITS = (Limit.GUARD_PROFILES_PER_TENANT, Limit.GUARD_TOPICS_PER_PROFILE, Limit.GUARDRAIL_RULES_PER_TENANT,
                 Limit.GUARD_CHECK_MAX_CHARS)


def _now() -> datetime:
    return datetime.now(UTC)


class ServiceStatusReporter:
    def __init__(self, model: Callable[[], Awaitable[str | None]], health: JudgeHealth, clock: Clock = _now) -> None:
        self._model, self._health, self._clock = model, health, clock

    async def status(self) -> ServiceStatus:
        model, error = await self._model(), await self._health.last()
        fresh = error is not None and (self._clock() - error.at).total_seconds() < JUDGE_ERROR_WINDOW_S
        return ServiceStatus(True, model, model is not None and not fresh, error)


@dataclass(frozen=True)
class StatusView:
    service: ServiceStatus
    floor_semantic: frozenset[Category]
    pack: Pack
    limits: Mapping[Limit, int]
    protection_off: bool


class GuardStatusService:
    def __init__(self, scope: GuardScope, pack: Pack, service: GuardStatus) -> None:
        self._scope, self._pack, self._service = scope, pack, service

    async def get(self, actor: Principal) -> StatusView:
        actor.require(Perm.GUARDRAILS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            stored = await uow.guard_floor.get()
            limits = await uow.effective_limits()
        floor = floor_from_json(stored.rules) if stored else EMPTY_FLOOR
        return StatusView(await self._service.status(), floor_semantic(floor), self._pack,
                          {k: limits[k] for k in STATUS_LIMITS}, stored.protection_off if stored else False)
