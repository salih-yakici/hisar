"""Koruma etkinliği (KS): günlük toplam; yalnızca işaret, yönlendirme, engel, "uygulansaydı" ve "denetlenmedi"
yazılır. Gün kurumun saat diliminde. Dene (`Source.TRY`) sayılmaz. Yalnızca etiket ve sayı (ADR-019 madde 5)."""
from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.guard.contract import Finding, Outcome, Source
from modules.guard.ports import ActivityCount, ActivityKey, GuardCheckScope
from modules.platform.contract import TenantTimezones

ACTIVITY_DAYS = (7, 30)
COUNTED = frozenset({Outcome.FLAGGED, Outcome.REDIRECTED, Outcome.BLOCKED, Outcome.WOULD_MASK, Outcome.WOULD_REDIRECT,
                     Outcome.WOULD_BLOCK, Outcome.UNCHECKED})


class ActivityService:
    def __init__(self, scope: GuardCheckScope, timezones: TenantTimezones,
                 clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._scope, self._timezones, self._clock = scope, timezones, clock

    async def today(self, tenant_id: UUID) -> date:
        return self._clock().astimezone(ZoneInfo(await self._timezones.timezone(tenant_id))).date()

    async def summary(self, actor: Principal, days: int) -> list[ActivityCount]:
        actor.require(Perm.GUARDRAILS_VIEW)
        if days not in ACTIVITY_DAYS:
            raise AppError("validation_error", 422, "Gün sayısı 7 ya da 30 olmalı")
        since = await self.today(actor.tenant_id) - timedelta(days=days - 1)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.guard_activity.since(since)

    async def record(self, tenant_id: UUID, profile_id: UUID | None, source: Source,
                     findings: Sequence[Finding]) -> None:
        """Denetim başına her (tür, etiket, sonuç) bir kez; akış turlarında çağıran ilk kez görülenleri verir
        (`StreamTracker.fresh`)."""
        counted = [f for f in findings if f.outcome in COUNTED]
        if source == Source.TRY or profile_id is None or not counted:
            return
        day = await self.today(tenant_id)
        async with self._scope(tenant_id) as uow:
            await uow.guard_activity.add([ActivityKey(day, profile_id, source.value, f.side.value, f.kind.value,
                                                      f.label, f.outcome.value) for f in counted])
