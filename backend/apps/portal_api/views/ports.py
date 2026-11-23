"""Görünümlerin bağımlılıkları (M6 K2): bileşimin kiracı işlemi (yalnızca okunan tablolar; tipler modül
sözleşmelerinden ve portlarından), gömme oturumu deposu, servis yoklaması."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID

from apps.portal_api.views.embed import EmbedSession
from hisar_core.jobs import Jobs
from hisar_core.limits import Limit
from modules.conversations.ports import ConversationRepository, FeedbackRepository, QuestionInsightRepository
from modules.evaluation.contract import EvalRecords
from modules.harness.contract import ActionWriteCounts, GeneratedFiles, RunStats
from modules.knowledge.contract import CollectionRepository
from modules.platform.ports import AuditLog, BillingRepository, TenantRepository, UserRepository
from modules.studio.ports import AssistantRepository, EmbedRepository


class ViewUnit(Protocol):
    """Görünümün okuduğu tablolar, bileşimin tek kiracı işleminde (aynı oturum)."""
    @property
    def assistants(self) -> AssistantRepository: ...
    @property
    def embeds(self) -> EmbedRepository: ...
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

    async def effective_limits(self) -> Mapping[Limit, int]: ...


ViewScope = Callable[[UUID], AbstractAsyncContextManager[ViewUnit]]


class EmbedSessionStore(Protocol):
    """Gömme oturumları (ADR-020): anahtar belirtecin özeti, ömür = belirteç ömrü."""

    async def put(self, digest: str, session: EmbedSession, ttl_s: int) -> None: ...

    async def get(self, digest: str) -> EmbedSession | None: ...


class ServiceProbe(Protocol):
    """Panel › servis durumu: iç servislerin sağlığı ve indeksleme kuyruğu (yalnızca durum, ayrıntı yok)."""

    async def check(self) -> dict[str, tuple[bool, int | None]]:
        """ad → (çalışıyor mu, kuyruk/sayı varsa)"""
        ...
