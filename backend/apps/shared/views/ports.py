"""Görünümlerin kiracı işlemi (M6 K2; portal-api ve ops-api): bileşimin tek işleminde yalnızca okunan tablolar; tipler
modül sözleşmelerinden ve portlarından."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID

from hisar_core.jobs import Jobs
from hisar_core.limits import Limit
from modules.conversations.ports import ConversationRepository, FeedbackRepository, QuestionInsightRepository
from modules.evaluation.contract import EvalRecords
from modules.guard.ports import GuardProfileRepository
from modules.harness.contract import ActionWriteCounts, GeneratedFiles, RunStats
from modules.knowledge.contract import CollectionRepository
from modules.platform.ports import AuditLog, BillingRepository, TenantRepository, UserRepository
from modules.studio.contract import GuardProfileReferences
from modules.studio.ports import AssistantRepository, EmbedRepository, GeneralAssistantRepository
from modules.voice.contract import VoiceAccess


class ViewUnit(Protocol):
    """Görünümün okuduğu tablolar, bileşimin tek kiracı işleminde (aynı oturum)."""
    @property
    def assistants(self) -> AssistantRepository: ...
    @property
    def embeds(self) -> EmbedRepository: ...
    @property
    def general_assistant(self) -> GeneralAssistantRepository: ...
    @property
    def collections(self) -> CollectionRepository: ...
    @property
    def conversations(self) -> ConversationRepository: ...
    @property
    def feedback(self) -> FeedbackRepository: ...
    @property
    def questions(self) -> QuestionInsightRepository: ...
    @property
    def evals(self) -> EvalRecords: ...
    @property
    def runs(self) -> RunStats: ...
    @property
    def actions(self) -> ActionWriteCounts: ...
    @property
    def generated_files(self) -> GeneratedFiles: ...
    @property
    def billing(self) -> BillingRepository: ...
    @property
    def tenants(self) -> TenantRepository: ...
    @property
    def users(self) -> UserRepository: ...
    @property
    def audit(self) -> AuditLog: ...
    @property
    def jobs(self) -> Jobs: ...
    @property
    def guard_profiles(self) -> GuardProfileRepository: ...
    @property
    def guard_references(self) -> GuardProfileReferences: ...
    @property
    def voices(self) -> VoiceAccess: ...           # görüşme sesi soruları (GSS; ses bileti)

    async def effective_limits(self) -> Mapping[Limit, int]: ...


ViewScope = Callable[[UUID], AbstractAsyncContextManager[ViewUnit]]

