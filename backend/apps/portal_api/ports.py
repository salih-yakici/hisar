"""portal-api'nin dış dünyaya bağımlılıkları (ANAYASA §4). Servisler yalnızca bunları bilir."""
from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol
from uuid import UUID

from apps.portal_api.domain.embed import EmbedSession
from hisar_core.jobs import Events, Jobs, Subscription
from hisar_core.limits import Limit, LimitsService
from modules.conversations.contract import ON_ASSISTANT_DELETED, ON_COLLECTION_DELETED
from modules.evaluation.contract import ON_ASSISTANT_DELETED as EVALUATION_ON_ASSISTANT_DELETED
from modules.evaluation.contract import EvalRecords
from modules.harness.contract import GeneratedFiles as GeneratedFileRepository  # noqa: F401 — H20 adım 10
from modules.harness.contract import RunStats as AssistantRunRepository  # noqa: F401
from modules.harness.contract import WebhookSettings as WebhookRepository  # noqa: F401
from modules.harness.contract import webhook_job  # noqa: F401 — harness sözleşmesi (M6)
from modules.knowledge.contract import (  # noqa: F401 — M2: knowledge sözleşmesi
    CollectionDeleted,
    CollectionRepository,
    DocumentRepository,
)
from modules.marketplace.contract import InstallationRemoved
from modules.platform.contract import (  # noqa: F401 — bildirim işi platform sözleşmesinde (HS)
    NOTIFY_QUEUE,
    NOTIFY_WORKFLOW,
    Approvals,
    Idempotency,
    Notice,
    notify_job,
)
from modules.platform.ports import (  # noqa: F401 — platform modülünün portları (M6)
    AuditLog,
    BillingRepository,
    GuardrailRepository,
    LimitHistory,
    SsoRepository,
    TenantRepository,
    UserRepository,
)
from modules.sandbox.contract import SandboxFiles  # noqa: F401 — M1 adım 6: sandbox sözleşmesi
from modules.studio.contract import ON_COLLECTION_DELETED as STUDIO_ON_COLLECTION_DELETED
from modules.studio.contract import AssistantDeleted

# İş tanımları (H17): servis `uow.jobs.enqueue(...)` ile verisiyle aynı transaction'da kuyruğa koyar.
PORTAL_APP = "hisar-portal"                    # portal-api süreç içi işçisi (DBOS)
# Webhook teslimi agent-service'in webhook-worker'ında; sözleşme agent_service.ports ile aynı (servisler birbirini
# import etmez)


# Modüller arası olaylar (HS adım 3, K2): abone listesi açık ve tek yerde; tüketiciler portal-api süreç içi işçisinde
EVENTS_QUEUE = "events"
ON_COLLECTION_DELETED_STUDIO = STUDIO_ON_COLLECTION_DELETED              # studio sözleşmesi (M6)
ON_COLLECTION_DELETED_CONVERSATIONS = ON_COLLECTION_DELETED   # conversations sözleşmesi (M5)
ON_ASSISTANT_DELETED_CONVERSATIONS = ON_ASSISTANT_DELETED
ON_ASSISTANT_DELETED_EVALUATION = EVALUATION_ON_ASSISTANT_DELETED        # evaluation sözleşmesi (M6)
EVENT_SUBSCRIPTIONS = (
    Subscription(CollectionDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, ON_COLLECTION_DELETED_STUDIO),
    Subscription(CollectionDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, ON_COLLECTION_DELETED_CONVERSATIONS),
    Subscription(AssistantDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, ON_ASSISTANT_DELETED_CONVERSATIONS),
    Subscription(AssistantDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, ON_ASSISTANT_DELETED_EVALUATION),
    # Kurulum kaldırma (MP adım 4b): tüketici harness, runs-worker'da (agent_service.ports ile aynı adlar)
    Subscription(InstallationRemoved.NAME, "hisar-runs", "harness-events", "harness.on_installation_removed"),
)


class EmbedSessionStore(Protocol):
    """Gömme oturumları (ADR-020): anahtar belirtecin özeti, ömür = belirteç ömrü."""

    async def put(self, digest: str, session: EmbedSession, ttl_s: int) -> None: ...

    async def get(self, digest: str) -> EmbedSession | None: ...


class ServiceProbe(Protocol):
    """Panel › servis durumu: iç servislerin sağlığı ve indeksleme kuyruğu (yalnızca durum, ayrıntı yok)."""

    async def check(self) -> dict[str, tuple[bool, int | None]]:
        """ad → (çalışıyor mu, kuyruk/sayı varsa)"""
        ...


class TenantUnitOfWork(Protocol):
    """Tek kiracı bağlamında tek işlem: repository'ler aynı tenant_session'ı paylaşır."""

    jobs: Jobs                   # iş kuyruğu: veriyle aynı transaction (H17)
    events: Events               # modüller arası olaylar: veriyle aynı transaction (HS)
    users: UserRepository
    tenants: TenantRepository
    audit: AuditLog
    idempotency: Idempotency                     # platform sözleşmesi
    collections: CollectionRepository
    documents: DocumentRepository
    assistants: Any                 # studio (StudioTablesFor, M4)
    guardrails: GuardrailRepository
    embeds: Any                 # studio (StudioTablesFor, M4)
    mcp: Any                 # connections (ConnectionsTablesFor, M3)
    evals: EvalRecords                  # evaluation sözleşmesi (H19); işlemle birlikte
    billing: BillingRepository
    runs: AssistantRunRepository
    conversations: Any                 # conversations (ConversationsTablesFor, M5)
    limits: LimitsService
    questions: Any                 # conversations (ConversationsTablesFor, M5)
    sso: SsoRepository
    feedback: Any                 # conversations (ConversationsTablesFor, M5)
    general_assistant: Any                 # studio (StudioTablesFor, M4)
    agent_settings: Any                 # studio (StudioTablesFor, M4)
    publish_rules: Any                 # studio (StudioTablesFor, M4)
    skills: Any                 # studio (StudioTablesFor, M4)
    generated_files: GeneratedFileRepository
    attachments: Any                 # conversations (ConversationsTablesFor, M5)
    webhooks: WebhookRepository
    tool_rules: Any                 # connections (ConnectionsTablesFor, M3)
    api_connections: Any                 # connections (ConnectionsTablesFor, M3)
    approvals: Approvals         # onay (dört göz): platform sözleşmesi (HS)
    limit_history: LimitHistory

    async def effective_limits(self) -> Mapping[Limit, int]: ...


class TenantScope(Protocol):
    def __call__(self, tenant_id: UUID) -> AbstractAsyncContextManager[TenantUnitOfWork]: ...


class OpsMcpQueue(Protocol):
    async def pending(self) -> list[dict]: ...

    async def tenant_of(self, connection_id) -> object | None: ...
