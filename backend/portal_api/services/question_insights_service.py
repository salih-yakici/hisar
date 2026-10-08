"""Soru konuları ayarı (ADR-033): kurum sahibi açar; kapatınca saklanan sorular ve konular hemen silinir."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from hisar_core.identity import Principal, Role
from portal_api.ports import TenantScope


@dataclass(frozen=True)
class QuestionInsightsView:
    enabled: bool
    changed_by: str | None
    changed_at: datetime | None
    retention_days: int
    min_people: int


class QuestionInsightsService:
    def __init__(self, scope: TenantScope, retention_days: int, min_people: int) -> None:
        self._scope, self._retention, self._min_people = scope, retention_days, min_people

    async def get(self, actor: Principal) -> QuestionInsightsView:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            enabled, _, by, at = await uow.questions.setting()
        return QuestionInsightsView(enabled, by, at, self._retention, self._min_people)

    async def set(self, actor: Principal, enabled: bool) -> QuestionInsightsView:
        actor.require_role(Role.OWNER)
        async with self._scope(actor.tenant_id) as uow:
            user = await uow.users.get_by_subject(actor.subject)
            who = user.email if user else actor.subject
            await uow.questions.set_enabled(enabled, who)
            await uow.audit.append("question_insights.enabled" if enabled else "question_insights.disabled",
                                   actor_type="user", user_id=user.id if user else None)
        return await self.get(actor)
