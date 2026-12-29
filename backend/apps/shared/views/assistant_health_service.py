"""Asistan sağlığı (ADR-031): gecikme, hata oranı (kategoriye göre), "bulamadım" oranı, koruma engelleri,
bağlı sistem (MCP) başarısı ve son hatalar. Kullanım raporu gibi owner/admin; içerik yok."""
from __future__ import annotations

from datetime import date, timedelta
from uuid import UUID

from apps.shared.views.assistant_health import (
    RECENT_ERRORS,
    AssistantHealth,
    ConnectionHealth,
    GuardBlocks,
    HealthReport,
    RecentError,
    Reliability,
    assistant_names,
    name_of,
)
from apps.shared.views.days import Clock, day_bounds, tenant_today
from apps.shared.views.ports import ViewScope
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.platform.contract import clean_range


class AssistantHealthService:
    def __init__(self, scope: ViewScope, retention_days: int, now: Clock) -> None:
        self._scope, self._retention, self._now = scope, retention_days, now

    async def report(self, actor: Principal, start: date | None, end: date | None) -> HealthReport:
        actor.require(Perm.ANALYTICS_VIEW)
        return await self.report_for_tenant(actor.tenant_id, start, end)

    async def report_for_tenant(self, tenant_id: UUID, start: date | None, end: date | None,
                                slug: str | None = None, *, days: int | None = None,
                                given_name: bool = True) -> HealthReport:
        """Yetki çağıranda: kurum yöneticisi (`report`) ya da operatör konsolu (ops-api, ADR-032). İçerik yok. Gün,
        aralık ve "bugün" kurumun diliminde (BK D3); `days`: kurumun bugününde biten son N gün (operatör).
        `given_name`: genel asistan kurumun verdiği adla mı (IKK); operatörde sabit ad."""
        async with self._scope(tenant_id) as uow:
            tz = await uow.tenants.timezone()
            today = tenant_today(tz, self._now())
            if days is not None:
                start, end = today - timedelta(days=days - 1), today
            start, end = clean_range(start, end, today)
            start = max(start, today - timedelta(days=self._retention - 1))     # saklama süresinden eskisi yok
            end = max(end, start)
            assistants = await uow.assistants.list()
            names = assistant_names(assistants, await uow.general_assistant.get() if given_name else None)
            rows = await uow.runs.per_assistant(start, end, slug, timezone=tz)
            categories = await uow.runs.errors_by_category(start, end, slug, timezone=tz)
            guards = await uow.runs.guard_blocks(start, end, slug, timezone=tz)
            reliability = await uow.runs.reliability(start, end, slug, timezone=tz)
            connections = await uow.runs.connections(start, end, slug, timezone=tz)
            recent = await uow.runs.recent_errors(start, end, RECENT_ERRORS, slug, timezone=tz)
            daily = await uow.runs.daily(start, end, slug, timezone=tz)
            pending = await uow.feedback.pending_candidates()
            ratings = await uow.feedback.counts_by_slug(*day_bounds(start, end, tz),
                                                        {a.id: a.slug for a in assistants})
        by_cat: dict[str, dict[str, int]] = {}
        for c in categories:
            by_cat.setdefault(c["assistant_slug"], {})[c["error_category"] or "internal"] = int(c["n"])
        return HealthReport(
            start, end,
            [AssistantHealth(r["assistant_slug"], name_of(r["assistant_slug"], names), int(r["runs"]),
                             int(r["answered"]), int(r["not_found"]), int(r["errors"]), int(r["avg_ms"] or 0),
                             int(r["p95_ms"] or 0), int(r.get("avg_context_tokens") or 0), int(r.get("windowed") or 0),
                             by_cat.get(r["assistant_slug"], {}), *ratings.get(r["assistant_slug"], (0, 0)))
             for r in rows],
            [GuardBlocks(g["rule"], int(g["n"])) for g in guards],
            [ConnectionHealth(c["connection"], int(c["calls"]), int(c["failed"]),
                              {k: int(c[k]) for k in ("unreachable", "tool_error", "timeout") if c[k]})
             for c in connections],
            [RecentError(e["started_at"], e["assistant_slug"], name_of(e["assistant_slug"], names), e["error_code"],
                         e["error_category"] or "internal", e["guard_rule"], e["request_id"], e.get("id"))
             for e in recent],
            self._retention, daily, pending,
            [Reliability(str(r["reason"]), int(r["n"])) for r in reliability],
        )
