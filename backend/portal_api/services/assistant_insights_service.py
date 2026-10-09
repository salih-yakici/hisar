"""Asistan detayı (kurum sahibi/yöneticisi): kullanım, sağlık, kalite skoru, bağlantılar, soru konuları, memnuniyet."""
from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from portal_api.domain.assistant_insights import EVAL_HISTORY, AssistantInsights, EvalScore, QuestionTopic
from portal_api.domain.evaluation import RunStatus
from portal_api.domain.usage import clean_range, fill_days, price_days, total
from portal_api.ports import TenantScope, UsageSource
from portal_api.services.assistant_health_service import AssistantHealthService
from portal_api.services.usage_service import assistant_tag


class AssistantInsightsService:
    def __init__(self, scope: TenantScope, usage: UsageSource, health: AssistantHealthService) -> None:
        self._scope, self._usage, self._health = scope, usage, health

    async def insights(self, actor: Principal, assistant_id: UUID, start: date | None, end: date | None,
                       today: date) -> AssistantInsights:
        actor.require_role(Role.OWNER, Role.ADMIN)
        start, end = clean_range(start, end, today)
        async with self._scope(actor.tenant_id) as uow:
            assistant = await uow.assistants.get(assistant_id)
            if assistant is None:
                raise AppError("not_found", 404, "Asistan bulunamadı")
            billing = await uow.billing.get()
            runs = [r for r in await uow.evals.runs(assistant_id, EVAL_HISTORY * 2)
                    if r.status == RunStatus.DONE and r.draft is None][:EVAL_HISTORY]
            enabled = await uow.questions.enabled()
            topics = await uow.questions.topics(assistant.slug) if enabled else ([], None)
            satisfaction = await uow.feedback.satisfaction(
                assistant.id, datetime.combine(start, time.min, UTC),
                datetime.combine(end + timedelta(days=1), time.min, UTC))
        days = price_days(await self._usage.tag_days(assistant_tag(actor.tenant_id, assistant.slug), start, end),
                          billing.price_factor)
        filled = fill_days(days, start, end)
        report = await self._health.report_for_tenant(actor.tenant_id, start, end, today, assistant.slug)
        return AssistantInsights(
            assistant.id, assistant.slug, assistant.name, start, end, filled, total(filled),
            report.assistants[0] if report.assistants else None, report.guard_blocks, report.connections,
            report.recent_errors,
            [EvalScore(r.id, r.finished_at, r.total, r.passed, r.partial, r.failed) for r in runs],
            enabled, [QuestionTopic(t["label"], t["questions"], t["people"], t["not_found"]) for t in topics[0]],
            topics[1], satisfaction)
