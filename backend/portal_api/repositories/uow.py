from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from uuid import UUID

from dbos import DBOSClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs
from hisar_core.jobs import Job, JobEvents
from hisar_core.limits import Limit, LimitsService
from hisar_core.limits.pg_store import PgLimitStore
from modules.connections.contract import ConnectionsTablesFor
from modules.evaluation.contract import EvalRecordsFor
from modules.harness.contract import HarnessTablesFor
from modules.knowledge.contract import KnowledgeTablesFor
from modules.platform.contract import ApprovalsFor, AuditLogFor, IdempotencyFor
from portal_api.ports import EVENT_SUBSCRIPTIONS
from portal_api.repositories.agent_settings import PgAgentSettingsRepository
from portal_api.repositories.assistants import PgAssistantRepository
from portal_api.repositories.attachments import PgAttachmentRepository
from portal_api.repositories.billing import PgBillingRepository
from portal_api.repositories.conversations import PgConversationRepository
from portal_api.repositories.embeds import PgEmbedRepository
from portal_api.repositories.feedback import PgFeedbackRepository
from portal_api.repositories.general_assistant import PgGeneralAssistantRepository
from portal_api.repositories.guardrails import PgGuardrailRepository
from portal_api.repositories.limits import PgLimitHistory
from portal_api.repositories.publish_rules import PgPublishRulesRepository
from portal_api.repositories.questions import PgQuestionInsightRepository
from portal_api.repositories.skills import PgSkillRepository
from portal_api.repositories.sso import PgSsoRepository
from portal_api.repositories.tenants import PgTenantRepository
from portal_api.repositories.users import PgUserRepository


class _NoJobs:
    """İş kuyruğu bağlanmamış kapsam (ör. depo testleri): kuyruğa koymaya çalışmak hatadır, sessizce düşmez."""

    async def enqueue(self, job: Job) -> None:
        raise RuntimeError("iş kuyruğu bağlanmadı (PgTenantScope jobs_client)")


class _NoEvals:
    """Değerlendirme deposu bağlanmamış kapsam (ör. depo testleri): kullanmak hatadır, sessizce düşmez."""

    def __getattr__(self, name: str):
        raise RuntimeError("değerlendirme deposu bağlanmadı (PgTenantScope evals)")


class PgTenantUnitOfWork:
    def __init__(self, session: AsyncSession, tenant_id: UUID, defaults: Mapping[Limit, int],
                 jobs_client: DBOSClient | None = None, *, audit: AuditLogFor,
                 approvals: ApprovalsFor, idempotency: IdempotencyFor, harness: HarnessTablesFor,
                 knowledge: KnowledgeTablesFor, connections: ConnectionsTablesFor,
                 evals: EvalRecordsFor | None = None) -> None:
        # İş, verisiyle aynı transaction'da kuyruğa girer (H17, ANAYASA §8)
        self.jobs = DbosJobs(session, jobs_client) if jobs_client is not None else _NoJobs()
        # Modüller arası olaylar (HS): her abone için bir iş, verisiyle aynı transaction'da
        self.events = JobEvents(self.jobs, EVENT_SUBSCRIPTIONS)
        self.users = PgUserRepository(session, tenant_id)
        self.tenants = PgTenantRepository(session, tenant_id)
        self.audit = audit(session, tenant_id)          # denetim kaydı: platform sözleşmesi (HS)
        # onay (dört göz): platform sözleşmesi (HS); istek, denetim ve bildirim işi bu transaction'da
        self.approvals = approvals(session, tenant_id, self.jobs, self.audit)
        self.idempotency = idempotency(session, tenant_id)   # platform sözleşmesi (§2 `idempotency_keys`)
        # knowledge tabloları knowledge sözleşmesinden (M2 adım 4): koleksiyon, doküman
        knowledge_tables = knowledge(session, tenant_id)
        self.collections, self.documents = knowledge_tables.collections, knowledge_tables.documents
        self.assistants = PgAssistantRepository(session, tenant_id)
        self.guardrails = PgGuardrailRepository(session, tenant_id)
        self.embeds = PgEmbedRepository(session, tenant_id)
        # bağlantı tabloları connections sözleşmesinden (M3): MCP, REST API, kurum kuralları
        connections_tables = connections(session, tenant_id)
        self.mcp = connections_tables.mcp
        # değerlendirme: evaluation modülü (H19), aynı transaction'da
        self.evals = evals(session, tenant_id) if evals is not None else _NoEvals()
        self.billing = PgBillingRepository(session, tenant_id)
        # harness tabloları harness sözleşmesinden (H20 adım 10, §15.3): koşu istatistikleri, dosya, webhook
        tables = harness(session, tenant_id)
        self.runs = tables.runs
        self.conversations = PgConversationRepository(session, tenant_id)
        self.questions = PgQuestionInsightRepository(session, tenant_id)
        self.sso = PgSsoRepository(session, tenant_id)
        self.feedback = PgFeedbackRepository(session, tenant_id)
        self.general_assistant = PgGeneralAssistantRepository(session, tenant_id)
        self.agent_settings = PgAgentSettingsRepository(session, tenant_id)
        self.publish_rules = PgPublishRulesRepository(session, tenant_id)
        self.skills = PgSkillRepository(session, tenant_id)
        self.generated_files = tables.generated_files
        self.attachments = PgAttachmentRepository(session, tenant_id)
        self.webhooks = tables.webhooks
        self.tool_rules, self.api_connections = connections_tables.tool_rules, connections_tables.api_connections
        self._limits = LimitsService(defaults, PgLimitStore(session))
        self.limits = self._limits                      # kurum istisnası: değiştir / varsayılana dön (operatör)
        self.limit_history = PgLimitHistory(session, tenant_id)
        self._tenant_id = tenant_id

    async def effective_limits(self) -> Mapping[Limit, int]:
        return await self._limits.effective(self._tenant_id)


class PgTenantScope:
    """TenantScope: tenant_session (RLS bağlamı + tek işlem) içinde repository'ler."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession], defaults: Mapping[Limit, int],
                 jobs_client: DBOSClient | None = None, *, audit: AuditLogFor, approvals: ApprovalsFor,
                 idempotency: IdempotencyFor, harness: HarnessTablesFor, knowledge: KnowledgeTablesFor,
                 connections: ConnectionsTablesFor, evals: EvalRecordsFor | None = None) -> None:
        self._sessions, self._defaults, self._jobs_client = sessions, defaults, jobs_client
        self._audit, self._approvals, self._evals = audit, approvals, evals
        self._idempotency, self._harness, self._knowledge = idempotency, harness, knowledge
        self._connections = connections

    @asynccontextmanager
    async def __call__(self, tenant_id: UUID) -> AsyncIterator[PgTenantUnitOfWork]:
        async with tenant_session(self._sessions, tenant_id) as s:
            yield PgTenantUnitOfWork(s, tenant_id, self._defaults, self._jobs_client, audit=self._audit,
                                     approvals=self._approvals, idempotency=self._idempotency,
                                     harness=self._harness, knowledge=self._knowledge,
                                     connections=self._connections, evals=self._evals)
