"""Değer raporu (KK-C, owner/admin): asistanların kuruma kazandırdığı — tamamlanan iş, bağlı sistemlere yazılan işlem,
görev koşusu, kullanan kişi, beğeni — ve tahmini kazanılan süre (iş × "bir iş kaç dakika"). Dakika asistan başına
kurumun girdiği değer, yoksa platformun önerilen varsayılanı (`value_minutes_per_run`); raporda "tahmini". İçerik yok.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from apps.shared.views.assistant_health import assistant_names, name_of
from apps.shared.views.days import Clock, day_bounds, tenant_today
from apps.shared.views.ports import ViewScope, ViewUnit
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.contract import clean_range, previous_range

MINUTES_MAX = 600


@dataclass(frozen=True)
class AssistantValue:
    slug: str
    name: str
    assistant_id: UUID | None      # yerleşik asistanda yok (dakikası düzenlenmez)
    done: int
    task_runs: int
    people: int
    writes: int
    rejected: int
    liked: int
    disliked: int
    minutes: int
    custom: bool                   # dakika kurumun girdiği (değilse önerilen varsayılan)

    @property
    def hours(self) -> float:
        return round(self.done * self.minutes / 60, 1)


@dataclass(frozen=True)
class Totals:
    hours: float = 0.0
    done: int = 0
    writes: int = 0
    rejected: int = 0
    auto_writes: int = 0
    task_runs: int = 0
    liked: int = 0
    disliked: int = 0


@dataclass(frozen=True)
class ValueReport:
    start: date
    end: date
    default_minutes: int
    totals: Totals
    previous: Totals
    assistants: list[AssistantValue] = field(default_factory=list[AssistantValue])


class ValueService:
    def __init__(self, scope: ViewScope, now: Clock) -> None:
        self._scope, self._now = scope, now

    async def report(self, actor: Principal, start: date | None, end: date | None) -> ValueReport:
        """Gün, aralık ve "bugün" kurumun diliminde (BK D3)."""
        actor.require(Perm.ANALYTICS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            tz = await uow.tenants.timezone()
            start, end = clean_range(start, end, tenant_today(tz, self._now()))
            prev_start, prev_end = previous_range(start, end)
            assistants = await uow.assistants.list()
            custom = await uow.assistants.value_minutes()
            default = (await uow.effective_limits())[Limit.VALUE_MINUTES_PER_RUN]
            ids = {a.slug: a.id for a in assistants}
            names = assistant_names(assistants, await uow.general_assistant.get())
            current = await self._period(uow, start, end, tz, ids, names, custom, default)
            previous = await self._period(uow, prev_start, prev_end, tz, ids, names, custom, default)
        rows = sorted(current[1], key=lambda a: (-a.hours, -a.done, a.name))
        return ValueReport(start, end, default, current[0], previous[0], rows)

    async def set_minutes(self, actor: Principal, assistant_id: UUID, minutes: int | None) -> None:
        """Asistanın "bir iş kaç dakika kazandırır" değeri; None = önerilen varsayılana dön. Denetimde."""
        actor.require(Perm.VALUE_MANAGE)
        if minutes is not None and not 0 <= minutes <= MINUTES_MAX:
            raise AppError("validation_error", 422, f"Dakika 0 ile {MINUTES_MAX} arasında olmalı")
        async with self._scope(actor.tenant_id) as uow:
            if await uow.assistants.get(assistant_id) is None:
                raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
            await uow.assistants.set_value_minutes(assistant_id, minutes)
            await uow.audit.append("assistant.value_minutes_changed", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "minutes": minutes})

    @staticmethod
    async def _period(uow: ViewUnit, start: date, end: date, tz: str, ids: dict[str, UUID], names: dict[str, str],
                      custom: dict[UUID, int | None], default: int) -> tuple[Totals, list[AssistantValue]]:
        runs = {r["assistant_slug"]: r for r in await uow.runs.value(start, end, timezone=tz)}
        s, e = day_bounds(start, end, tz)
        writes, auto = await uow.actions.write_counts(s, e)
        writes = {slug.removeprefix("assistant:"): w for slug, w in writes.items()}
        ratings = await uow.feedback.counts_by_slug(s, e, {v: k for k, v in ids.items()})
        rows: list[AssistantValue] = []
        for slug in sorted(set(runs) | set(writes)):
            r = runs.get(slug, {})
            aid = ids.get(slug)
            own = custom.get(aid) if aid else None
            up, down = ratings.get(slug, (0, 0))
            approved, rejected = writes.get(slug, (0, 0))
            rows.append(AssistantValue(slug, name_of(slug, names), aid, int(r.get("done") or 0),
                                       int(r.get("task_runs") or 0), int(r.get("people") or 0), approved, rejected,
                                       up, down, default if own is None else own, own is not None))
        totals = Totals(round(sum(a.hours for a in rows), 1), sum(a.done for a in rows), sum(a.writes for a in rows),
                        sum(a.rejected for a in rows), auto, sum(a.task_runs for a in rows),
                        sum(a.liked for a in rows), sum(a.disliked for a in rows))
        return totals, rows
