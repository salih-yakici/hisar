"""Asistan sağlığı (ADR-031): gecikme, hata oranı (kategoriye göre), "bulamadım" oranı, koruma engelleri,
bağlı sistem (MCP) başarısı ve son hatalar. Kullanım raporu gibi owner/admin; içerik yok."""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from apps.portal_api.views.assistant_health import (
    RECENT_ERRORS,
    AssistantHealth,
    ConnectionHealth,
    GuardBlocks,
    HealthReport,
    RecentError,
    Reliability,
    name_of,
)
from apps.portal_api.views.ports import ViewScope
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.platform.contract import clean_range


class AssistantHealthService:
    def __init__(self, scope: ViewScope, retention_days: int) -> None:
        self._scope, self._retention = scope, retention_days

    async def report(self, actor: Principal, start: date | None, end: date | None, today: date) -> HealthReport:
        actor.require(Perm.ANALYTICS_VIEW)
        return await self.report_for_tenant(actor.tenant_id, start, end, today)

    async def report_for_tenant(self, tenant_id: UUID, start
: date | None, end: date | None, today: date,
                                slug: str | None = None) -> HealthReport:
        """Yetki çağıranda: kurum yöneticisi (`report`) ya da operatör konsolu (ops-api, ADR-032). İçerik yok."""
        start, end = clean_range(start, end, today)
        start = max(start, today - timedelta(days=self._retention - 1))     # saklama süresinden eskisi yok
        end = max(end, start)
        async with self._scope(tenant_id) as uow:
            assistants = await uow.assistants.list()
            names = {a.slug: a.name for a in assistants}
            rows = await uow.runs.per_assistant(start, end, slug)
            categories = await uow.runs.errors_by_category(start, end, slug)
            guards = await uow.runs.guard_blocks(start, end, slug)
            reliability = await uow.runs.reliability(start, end, slug)
            connections = await uow.runs.connections(start, end, slug)
            recent = await uow.runs.recent_errors(start, end, RECENT_ERRORS, slug)
            daily = await uow.runs.daily(start, end, slug)
            pending = await uow.feedback.pending_candidates()
            day = datetime.min.time()
            ratings = await uow.feedback.counts_by_slug(datetime.combine(start, day, UTC),
                                                        datetime.combine(end + timedelta(days=1), day, UTC),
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
