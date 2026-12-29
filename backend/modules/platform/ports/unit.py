"""platform modülünün kiracı işlemi (M6 K3): bileşimin tek transaction'ı; servisler yalnızca bu protokolü görür.
Öznitelikler salt okunur (`property`): bileşimin işlemi her modülün dar sözleşmesini aynı adla taşır."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID

from hisar_core.jobs import Events, Jobs
from hisar_core.limits import Limit, LimitsService
from hisar_core.resource_access import GroupReferences
from modules.conversations.contract import QuestionSettings
from modules.platform.contract import Approvals, Idempotency
from modules.platform.ports.audit import AuditLog
from modules.platform.ports.core import (
    BillingRepository,
    LimitHistory,
    SsoRepository,
    TenantLogoRepository,
    TenantRepository,
    UserRepository,
)
from modules.studio.contract import AssistantLookup, GeneralAssistantLookup


class PlatformUnit(Protocol):
    """Kiracı bağlamlı tek transaction: platform tabloları + denetim / onay / idempotency / iş kuyruğu + kısıtlar.
    Bileşimin kiracı işlemi sağlar (M6 K3). Kurum özetinin okuduğu diğer modül verisi dar sözleşmelerle."""
    @property
    def users(self) -> UserRepository: ...
    @property
    def tenants(self) -> TenantRepository: ...
    @property
    def tenant_logo(self) -> TenantLogoRepository: ...
    @property
    def audit(self) -> AuditLog: ...
    @property
    def billing(self) -> BillingRepository: ...
    @property
    def sso(self) -> SsoRepository: ...
    @property
    def limits(self) -> LimitsService: ...
    @property
    def limit_history(self) -> LimitHistory: ...
    @property
    def approvals(self) -> Approvals: ...
    @property
    def idempotency(self) -> Idempotency: ...
    @property
    def jobs(self) -> Jobs: ...
    @property
    def events(self) -> Events: ...
    @property
    def assistants(self) -> AssistantLookup: ...
    # YT3 K6: grup silmede sayım / temizlik (RESOURCES sahipleri)
    @property
    def group_references(self) -> Sequence[GroupReferences]: ...
    @property
    def general_assistant(self) -> GeneralAssistantLookup: ...
    @property
    def questions(self) -> QuestionSettings: ...

    async def effective_limits(self) -> Mapping[Limit, int]: ...


PlatformScope = Callable[[UUID], AbstractAsyncContextManager[PlatformUnit]]
