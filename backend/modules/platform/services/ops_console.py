"""Operatör konsolu (ADR-029): başvurular, kurumlar, askıya alma, MCP onayı — CLI'ın web karşılığı.

Sağlama işlemleri CLI ile aynı ProvisioningService'ten geçer (kilit, denetim kaydı, bildirim aynı); denetim
kaydındaki aktör kişiye bağlı operatör (`ops:<e-posta>`). Kurum verisine bakış yalnızca sayılar ve kullanım.
"""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.text import clean_text
from modules.connections.contract import McpConnection, McpConnections
from modules.platform.contract import (
    DayUsage,
    Metrics,
    TenantStatus,
    by_model,
    fill_days,
    price_days,
    relabel_models,
    total,
)
from modules.platform.domain.billing import clean_billing
from modules.platform.domain.operator import TenantDetail, TenantSummary
from modules.platform.ports import ApiKeyGateway, McpReviewQueue, OpsDirectory, TeamAdmin, UsageSource
from modules.platform.services.ops_limits import OPS_NOTE_MIN
from modules.platform.services.provisioning import ProvisioningService

USAGE_DAYS = 30
_WITH_TEAM = {TenantStatus.ACTIVE.value, TenantStatus.SUSPENDED.value}
_USAGE_CONCURRENCY = 8
CONSOLE_REASON_MAX = 500
Row = dict[str, Any]       # dizin satırı (kurum, sayılar): veritabanı işlevinin sütunları


class OpsConsoleService:
    def __init__(self, provisioning: ProvisioningService, directory: OpsDirectory, mcp_queue: McpReviewQueue,
                 mcp: McpConnections, usage: UsageSource, model_label: Callable[[str], str] = str,
                 teams: TeamAdmin | None = None, keys: ApiKeyGateway | None = None) -> None:
        self._provisioning, self._directory = provisioning, directory
        self._mcp_queue, self._mcp, self._usage, self._label = mcp_queue, mcp, usage, model_label
        self._teams, self._keys = teams, keys

    # --- başvurular ---------------------------------------------------------------------------------
    async def applications(self) -> list[TenantSummary]:
        """Onay bekleyenler ve yarıda kalan kurulumlar (provisioning: "tamamla" ile sürdürülür)."""
        rows = await self._directory.list(TenantStatus.PENDING_APPROVAL)
        rows += await self._directory.list(TenantStatus.PROVISIONING)
        return [_summary(r) for r in sorted(rows, key=lambda r: r["created_at"])]

    async def approve(self, slug: str, actor: str) -> TenantSummary:
        entry = await self._entry(slug)
        if entry["status"] == TenantStatus.PROVISIONING.value:
            await self._provisioning.resume(slug, actor)
        else:
            await self._provisioning.approve(slug, actor)
        return await self._summary_of(slug)

    async def reject(self, slug: str, actor: str, reason: str) -> None:
        await self._provisioning.reject(slug, actor, _reason(reason))

    # --- kurumlar -----------------------------------------------------------------------------------
    async def tenants(self, status: TenantStatus | None, today: date) -> list[TenantSummary]:
        rows = await self._directory.list(status)
        stats = {s["tenant_id"]: s for s in await self._directory.stats()}
        start = today - timedelta(days=USAGE_DAYS - 1)
        gate = asyncio.Semaphore(_USAGE_CONCURRENCY)

        async def usage_of(row: Row) -> Metrics:
            team = _team(stats.get(row["tenant_id"]))
            if not team or row["status"] not in _WITH_TEAM:
                return Metrics()
            async with gate:
                try:
                    return total(await self._usage.team_days(team, start, today))
                except AppError:            # kullanım alınamazsa liste yine döner (LiteLLM kapalı)
                    return Metrics()

        usages = await asyncio.gather(*(usage_of(r) for r in rows))
        return [_summary(r, stats.get(r["tenant_id"]), u) for r, u in zip(rows, usages, strict=True)]

    async def tenant(self, slug: str, today: date) -> TenantDetail:
        entry = await self._entry(slug)
        stat = next((s for s in await self._directory.stats() if s["tenant_id"] == entry["tenant_id"]), None)
        start = today - timedelta(days=USAGE_DAYS - 1)
        days: list[DayUsage] = []
        team = _team(stat)
        if team:
            days = relabel_models(await self._usage.team_days(team, start, today), self._label)
        listed = fill_days(days, start, today)
        summary = _summary(entry, stat, total(listed))
        daily = price_days(listed, summary.price_factor)            # müşterinin gördüğü fiyatla
        month = await self._keys.team_spend(team) if team and self._keys else 0.0
        return TenantDetail(summary, daily, by_model(daily), round(month * summary.price_factor, 6))

    async def set_billing(self, slug: str, price_factor: float, monthly_budget: float | None,
                          actor: str) -> TenantSummary:
        """Kurum fiyatı ve aylık bütçe (ADR-030). Önce veritabanı (denetim kaydı aynı işlemde), sonra LiteLLM takım
        bütçesi LİSTE biriminde (bütçe / çarpan, takvim ayı). LiteLLM adımı başarısızsa işlem aynı değerle
        yeniden gönderilir (idempotent)."""
        billing = clean_billing(price_factor, monthly_budget)
        entry = await self._entry(slug)
        await self._directory.set_billing(entry["tenant_id"], billing, actor)
        stat = await self._stat(entry["tenant_id"])
        team = _team(stat)
        if team and self._teams:
            await self._teams.set_team_budget(team, billing.to_list(billing.monthly_budget))
        return _summary(entry, stat)

    async def suspend(self, slug: str, actor: str, reason: str) -> int:
        return await self._provisioning.suspend(slug, actor, _reason(reason))

    async def reactivate(self, slug: str, actor: str) -> int:
        return await self._provisioning.reactivate(slug, actor)

    # --- MCP onayı (ADR-021) ------------------------------------------------------------------------
    async def mcp_pending(self) -> list[Row]:
        """Kuyruk (connections) + kurumun kısa adı (platform dizini)."""
        slugs = {r["tenant_id"]: r["slug"] for r in await self._directory.list()}
        return [{**q, "tenant_slug": slugs.get(q["tenant_id"])} for q in await self._mcp_queue.pending()]

    async def mcp_review(self, connection_id: UUID, *, approve: bool, actor: str, note: str | None) -> McpConnection:
        tenant_id = await self._mcp_queue.tenant_of(connection_id)
        if tenant_id is None:
            raise AppError("not_found", 404, "Bağlantı bulunamadı")
        if not approve:
            note = _reason(note or "")
        return await self._mcp.review(tenant_id, connection_id, approve=approve, actor=actor, note=note)

    # --- yardımcılar --------------------------------------------------------------------------------
    async def _entry(self, slug: str) -> Row:
        entry = next((r for r in await self._directory.list() if r["slug"] == slug), None)
        if entry is None:
            raise AppError("tenant_not_found", 404, "Kurum bulunamadı")
        return entry

    async def _stat(self, tenant_id: UUID) -> Row | None:
        return next((x for x in await self._directory.stats() if x["tenant_id"] == tenant_id), None)

    async def _summary_of(self, slug: str) -> TenantSummary:
        return _summary(await self._entry(slug))


def _reason(reason: str) -> str:
    return clean_text(reason, CONSOLE_REASON_MAX, "Gerekçe", min_len=OPS_NOTE_MIN)


def _team(stat: Row | None) -> str | None:
    return stat.get("litellm_team_id") if stat else None


def _summary(row: Row, stat: Row | None = None, usage: Metrics | None = None) -> TenantSummary:
    stat = stat or {}
    return TenantSummary(
        tenant_id=row["tenant_id"], slug=row["slug"], name=row.get("name") or row["slug"], status=row["status"],
        requester_domain=row.get("requester_email_domain"), created_at=row["created_at"],
        users=int(stat.get("n_users") or 0), collections=int(stat.get("n_collections") or 0),
        documents=int(stat.get("n_documents") or 0), assistants=int(stat.get("n_assistants") or 0),
        last_activity=stat.get("last_activity"), usage=usage or Metrics(),
        price_factor=float(stat.get("price_factor") or 1), monthly_budget=_num(stat.get("monthly_budget")),
    )


def _num(v: Decimal | float | None) -> float | None:     # NUMERIC sütun
    return None if v is None else float(v)
