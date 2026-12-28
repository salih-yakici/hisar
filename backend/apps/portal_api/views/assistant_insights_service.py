"""Asistan detayı (kurum sahibi/yöneticisi): kullanım, sağlık, kalite skoru, bağlantılar, soru konuları, memnuniyet.
Analitik'in asistan görünümü (ADR-038 eki) slug ile çalışır: yerleşik asistanlar (genel, doküman) dahil; onlarda
değerlendirme ve soru konuları yoktur."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from apps.portal_api.views.assistant_insights import EVAL_HISTORY, AssistantInsights, EvalScore, QuestionTopic
from apps.portal_api.views.usage_service import assistant_tag
from apps.shared.views.assistant_health import BUILTIN_NAMES
from apps.shared.views.assistant_health_service import AssistantHealthService
from apps.shared.views.days import Clock, day_bounds, tenant_today
from apps.shared.views.ports import ViewScope
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from hisar_core.resource_access import Level
from modules.evaluation.contract import RunStatus
from modules.platform.contract import clean_range, fill_days, price_days, total
from modules.platform.ports import UsageSource
from modules.studio.contract import require_level

_NOT_FOUND = ("assistant_not_found", 404, "Asistan bulunamadı")


class AssistantInsightsService:
    def __init__(self, scope: ViewScope, usage: UsageSource, health: AssistantHealthService, now: Clock) -> None:
        self._scope, self._usage, self._health, self._now = scope, usage, health, now

    async def insights(self, actor: Principal, assistant_id: UUID, start: date | None,
                       end: date | None) -> AssistantInsights:
        actor.require(Perm.ANALYTICS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            # Modül izninde (YT3 kapsam dışı) ama kullanamadığı asistan kişiye yok (404)
            assistant = require_level(actor, await uow.assistants.get(assistant_id), Level.USE)
        return await self.by_slug(actor, assistant.slug, start, end)

    async def by_slug(self, actor: Principal, slug: str, start: date | None, end: date | None) -> AssistantInsights:
        """Gün, aralık ve "bugün" kurumun diliminde (BK D3)."""
        actor.require(Perm.ANALYTICS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            tz = await uow.tenants.timezone()
            start, end = clean_range(start, end, tenant_today(tz, self._now()))
            since, until = day_bounds(start, end, tz)
            assistant = next((a for a in await uow.assistants.list() if a.slug == slug), None)
            if assistant is None and slug not in BUILTIN_NAMES:
                raise AppError(*_NOT_FOUND)
            billing = await uow.billing.get()
            runs, enabled = [], False
            topics: tuple[list[dict[str, Any]], datetime | None] = ([], None)
            if assistant is not None:
                runs = [r for r in await uow.evals.runs(assistant.id, EVAL_HISTORY * 2)
                        if r.status == RunStatus.DONE and r.draft is None and r.base_for_run_id is None][:EVAL_HISTORY]
                enabled = await uow.questions.enabled()
                topics = await uow.questions.topics(slug) if enabled else ([], None)
                satisfaction = await uow.feedback.satisfaction(assistant.id, since, until)
            else:
                satisfaction = await uow.feedback.satisfaction_by_slug(slug, since, until)
            ratings = await uow.feedback.ratings_daily(slug, since, until, assistant.id if assistant else None,
                                                       timezone=tz)
            health_daily = await uow.runs.daily(start, end, slug, timezone=tz)
        days = price_days(await self._usage.tag_days(assistant_tag(actor.tenant_id, slug), start, end),
                          billing.price_factor)
        filled = fill_days(days, start, end)
        report = await self._health.report_for_tenant(actor.tenant_id, start, end, slug)
        return AssistantInsights(
            assistant.id if assistant else None, slug, assistant.name if assistant else BUILTIN_NAMES[slug],
            start, end, filled, total(filled),
            report.assistants[0] if report.assistants else None, report.guard_blocks, report.connections,
            report.recent_errors,
            [EvalScore(r.id, r.finished_at, r.total, r.passed, r.partial, r.failed) for r in runs],
            enabled, [QuestionTopic(t["label"], t["questions"], t["people"], t["not_found"]) for t in topics[0]],
            topics[1], satisfaction, builtin=assistant is None, ratings_daily=ratings, health_daily=health_daily,
            reliability=report.reliability)
