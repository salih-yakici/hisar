"""Operatör: kurumlar arası asistan sağlığı (ADR-032). Yalnızca sayılar ve eşik işaretleri; kurum ayrıntısında
kurum yöneticisinin gördüğü raporun aynısı (içerik yok); yalnız genel asistana kurumun verdiği ad görünmez (IKK)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from apps.shared.views.assistant_health import (
    HealthReport,
    HealthThresholds,
    OpsAssistantHealth,
    flags_of,
    name_of,
    ops_sort_key,
)
from apps.shared.views.assistant_health_service import AssistantHealthService
from hisar_core.errors import AppError
from modules.platform.ports import OpsDirectory

PERIODS = (1, 7, 30)


class OpsHealthService:
    def __init__(self, directory: OpsDirectory, health: AssistantHealthService, thresholds: HealthThresholds) -> None:
        self._directory, self._health, self._t = directory, health, thresholds

    @property
    def thresholds(self) -> HealthThresholds:
        return self._t

    async def overview(self, days: int, now: datetime | None = None) -> list[OpsAssistantHealth]:
        if days not in PERIODS:
            raise AppError("validation_error", 422, f"days {PERIODS} olmalı")
        since = (now or datetime.now(UTC)) - timedelta(days=days)
        tenants = {r["tenant_id"]: r for r in await self._directory.list()}
        rows: list[OpsAssistantHealth] = []
        for r in await self._directory.assistant_health(since):
            tenant = tenants.get(r["tenant_id"])
            if tenant is None:
                continue
            runs = int(r["runs"])
            rows.append(OpsAssistantHealth(
                tenant["slug"], tenant.get("name") or tenant["slug"], r["assistant_slug"],
                name_of(r["assistant_slug"], {r["assistant_slug"]: r["assistant_name"]} if r["assistant_name"] else {}),
                runs, int(r["not_found"]), int(r["errors"]), int(r["our_errors"]), int(r["avg_ms"] or 0),
                int(r["p95_ms"] or 0), int(r["avg_context_tokens"] or 0),
                flags_of(runs, int(r["our_errors"]), int(r["not_found"]), int(r["p95_ms"] or 0), self._t),
                int(r.get("liked") or 0), int(r.get("disliked") or 0)))
        return sorted(rows, key=ops_sort_key)

    async def tenant_report(self, slug: str, days: int) -> HealthReport:
        """Kurumun son `days` günü, kurumun bugününde biten (BK D3). Genel asistan sabit adıyla (IKK)."""
        entry = next((r for r in await self._directory.list() if r["slug"] == slug), None)
        if entry is None:
            raise AppError("tenant_not_found", 404, "Kurum bulunamadı")
        return await self._health.report_for_tenant(entry["tenant_id"], None, None, days=days, given_name=False)
