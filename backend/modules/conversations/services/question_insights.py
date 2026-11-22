"""Soru konuları ayarı (ADR-033): kurum sahibi açar; kapatınca saklanan sorular ve konular hemen silinir."""
from __future__ import annotations

from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.conversations.contract import QuestionInsightsView
from modules.conversations.ports import ConversationsScope


class QuestionInsightsService:
    def __init__(self, scope: ConversationsScope, retention_days: int, min_people: int) -> None:
        self._scope, self._retention, self._min_people = scope, retention_days, min_people

    async def get(self, actor: Principal) -> QuestionInsightsView:
        actor.require(Perm.INSIGHTS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            enabled, _, by, at = await uow.questions.setting()
        return QuestionInsightsView(enabled, by, at, self._retention, self._min_people)

    async def set(self, actor: Principal, enabled: bool) -> QuestionInsightsView:  # noqa: FBT001 DZ2 taban (ADR-094)
        actor.require(Perm.INSIGHTS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            user = await uow.users.get_by_subject(actor.subject)
            who = user.email if user else actor.subject
            await uow.questions.set_enabled(enabled, who)
            await uow.audit.append("question_insights.enabled" if enabled else "question_insights.disabled",
                                   actor_type="user", user_id=user.id if user else None)
        return await self.get(actor)
