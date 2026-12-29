"""Bileşimin kiracı işlemi (M6 K3; portal-api ve ops-api): tek `tenant_session` içinde modüllerin tabloları."""
from collections.abc import AsyncGenerator, Callable, Mapping
from contextlib import asynccontextmanager
from functools import partial
from types import SimpleNamespace
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.datastructures import State

from apps.shared.wiring.events import EVENT_SUBSCRIPTIONS
from hisar_core.db import tenant_session
from hisar_core.durable import DbosJobs, JobsClient
from hisar_core.jobs import Job, JobEvents
from hisar_core.limits import Limit, LimitsService
from hisar_core.limits.pg_store import PgLimitStore
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.connections.contract import ConnectionsTablesFor
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.conversations.contract import ConversationsTablesFor
from modules.evaluation.adapters.pg_evals import PgEvalStore
from modules.evaluation.ports import EvalStore
from modules.guard.adapters.pg_activity import PgActivityRepository
from modules.guard.adapters.pg_floors import PgFloorRepository
from modules.guard.adapters.pg_profiles import PgProfileRepository
from modules.guard.adapters.pg_reader import PgGuardProfiles
from modules.guard.adapters.pg_tables import PgGuardTables
from modules.guard.contract import GuardTablesFor
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.harness.contract import HarnessTablesFor
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.contract import KnowledgeTablesFor
from modules.marketplace.adapters.pg_tables import PgMarketplaceTables
from modules.marketplace.contract import MarketplaceTablesFor
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_billing import PgBillingRepository
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.platform.adapters.pg_limit_history import PgLimitHistory
from modules.platform.adapters.pg_sso import PgSsoRepository
from modules.platform.adapters.pg_tenant_logos import PgTenantLogoRepository
from modules.platform.adapters.pg_tenants import PgTenantRepository
from modules.platform.adapters.pg_users import PgUserRepository
from modules.platform.contract import ApprovalsFor, IdempotencyFor
from modules.platform.ports import AuditLog
from modules.studio.adapters.pg_tables import PgStudioTables
from modules.studio.contract import StudioTablesFor
from modules.voice.adapters.pg_tables import PgVoiceTables
from modules.voice.contract import VoiceTablesFor

# Süreç durumu: portal `app.state`, ops `app.state`; ops CLI ve betiklerde aynı adlı öznitelikler (SimpleNamespace)
AppState = State | SimpleNamespace

# Portalın denetim kaydı okuma da yapar (genel bakış, erişim geçmişi): sözleşmenin yalnızca ekleyen `AuditLogFor`'u
# değil, platformun tam `AuditLog` portu (uygulaması `PgAuditLog`).
AuditFor = Callable[[AsyncSession, UUID], AuditLog]
# evaluation'ın deposu: sözleşmedeki `EvalRecords` (studio, conversations, görünümler) + kendi `EvalUnit`'i (bileşim)
EvalStoreFor = Callable[[AsyncSession, UUID], EvalStore]


class _NoJobs:
    """İş kuyruğu bağlanmamış kapsam (ör. depo testleri): kuyruğa koymaya çalışmak hatadır, sessizce düşmez."""

    async def enqueue(self, job: Job) -> None:
        raise RuntimeError("iş kuyruğu bağlanmadı (PgTenantScope jobs_client)")


class _NoVoices:
    """Ses tabloları bağlanmamış kapsam (ör. depo testleri): kullanmak hatadır, sessizce düşmez."""

    async def groups(self):
        raise RuntimeError("ses tabloları bağlanmadı (PgTenantScope voice)")

    async def call_voice(self, voice_id: str):
        raise RuntimeError("ses tabloları bağlanmadı (PgTenantScope voice)")

    async def unfit_for_general(self, voice_id: str):
        raise RuntimeError("ses tabloları bağlanmadı (PgTenantScope voice)")


class PgTenantUnitOfWork:
    def __init__(self, session: AsyncSession, tenant_id: UUID, defaults: Mapping[Limit, int],
                 jobs_client: JobsClient | None = None, *, audit: AuditFor,
                 approvals: ApprovalsFor, idempotency: IdempotencyFor, harness: HarnessTablesFor,
                 knowledge: KnowledgeTablesFor, connections: ConnectionsTablesFor, studio: StudioTablesFor,
                 conversations: ConversationsTablesFor, evals: EvalStoreFor | None = None,
                 marketplace: MarketplaceTablesFor | None = None, voice: VoiceTablesFor | None = None,
                 guard: GuardTablesFor | None = None) -> None:
        # İş, verisiyle aynı transaction'da kuyruğa girer (H17, ANAYASA §8)
        self.jobs = DbosJobs(session, jobs_client) if jobs_client is not None else _NoJobs()
        # Modüller arası olaylar (HS): her abone için bir iş, verisiyle aynı transaction'da
        self.events = JobEvents(self.jobs, EVENT_SUBSCRIPTIONS)
        self.users = PgUserRepository(session, tenant_id)
        self.tenants = PgTenantRepository(session, tenant_id)
        self.tenant_logo = PgTenantLogoRepository(session, tenant_id)
        self.audit = audit(session, tenant_id)          # denetim kaydı: platform sözleşmesi (HS)
        # onay (dört göz): platform sözleşmesi (HS); istek, denetim ve bildirim işi bu transaction'da
        self.approvals = approvals(session, tenant_id, self.jobs, self.audit)
        self.idempotency = idempotency(session, tenant_id)   # platform sözleşmesi (§2 `idempotency_keys`)
        # knowledge tabloları knowledge sözleşmesinden (M2 adım 4): koleksiyon, doküman
        knowledge_tables = knowledge(session, tenant_id)
        self.collections, self.documents = knowledge_tables.collections, knowledge_tables.documents
        # studio tabloları studio sözleşmesinden (M4): asistan, sürüm, skill, yayın kuralı, kurum ayarları, gömme
        studio_tables = studio(session, tenant_id)
        self.assistants, self.embeds = studio_tables.assistants, studio_tables.embeds
        self.catalog_templates = studio_tables.catalog_templates        # operatör şablonları (SK)
        # guard tabloları guard sözleşmesinden (KS): profiller, taban, etkinlik; profili kullanan asistan sayısı
        # studio'nun dar okumasıyla aynı işlemde (`GuardUnit`)
        self._guard: PgGuardTables | None = guard(session, tenant_id) if guard is not None else None
        self.guard_references = studio_tables.guard_profile_refs
        # bağlantı tabloları connections sözleşmesinden (M3): MCP, REST API, kurum kuralları
        connections_tables = connections(session, tenant_id)
        self.mcp = connections_tables.mcp
        # Kurum seslerinin kullanır grupları (voice sözleşmesi; studio bağımlılık uyarısı, YT3 K9)
        voice_tables = voice(session, tenant_id) if voice is not None else None
        self.voices = voice_tables.access if voice_tables is not None else _NoVoices()
        # Grup silmede kayıtlardaki yollar (YT3 K6): her tablo sahibinin uygulaması, aynı işlemde (B1). Pazaryeri ve
        # ses tabloları portalın bileşiminde bağlanır (grup silme portalda); bağlanmamış kapsamda sayılmaz.
        # Proje paylaşımları da (PPY): conversations tabloları burada kurulur.
        conversation_tables = conversations(session, tenant_id)
        self.group_references = (studio_tables.group_refs, knowledge_tables.group_refs, connections_tables.group_refs,
                                 conversation_tables.group_refs,
                                 *((marketplace(session, tenant_id).group_refs,) if marketplace is not None else ()),
                                 *((voice_tables.group_refs,) if voice_tables is not None else ()))
        # değerlendirme: evaluation modülü (H19), aynı transaction'da
        self._evals = evals(session, tenant_id) if evals is not None else None
        self.billing = PgBillingRepository(session, tenant_id)
        # harness tabloları harness sözleşmesinden (H20 adım 10, §15.3): koşu istatistikleri, dosya, webhook
        tables = harness(session, tenant_id)
        self.runs = tables.runs
        # conversations tabloları conversations sözleşmesinden (M5): konuşma, ek, geri bildirim, soru konuları
        self.conversations, self.questions = conversation_tables.conversations, conversation_tables.questions
        self.sso = PgSsoRepository(session, tenant_id)
        self.feedback = conversation_tables.feedback
        self.general_assistant, self.agent_settings = studio_tables.general_assistant, studio_tables.agent_settings
        self.publish_rules, self.skills = studio_tables.publish_rules, studio_tables.skills
        self.generated_files = tables.generated_files
        self.attachments = conversation_tables.attachments
        self.projects = conversation_tables.projects     # kişisel projeler (KPA)
        self.project_prompts = conversation_tables.project_prompts      # hazır prompt'lar (PPY)
        self.project_shares = conversation_tables.project_shares        # proje paylaşımları (PPY)
        self.webhooks = tables.webhooks
        self.memory = tables.memory                     # kullanıcı ve asistan belleği (AM5)
        self.tasks = tables.tasks                       # otonom görevler (OT O1)
        self.workload = tables.workload                 # asistanın süren işi ve görevleri (AR)
        self.actions = tables.actions                   # asistan işlemine dört göz (KK-B)
        self.tool_rules, self.api_connections = connections_tables.tool_rules, connections_tables.api_connections
        self._limits = LimitsService(defaults, PgLimitStore(session))
        self.limits = self._limits                      # kurum istisnası: değiştir / varsayılana dön (operatör)
        self.limit_history = PgLimitHistory(session, tenant_id)
        self._tenant_id = tenant_id

    def _guard_tables(self) -> PgGuardTables:
        """guard tabloları bağlanmamış kapsam (ör. depo testleri): kullanmak hatadır, sessizce düşmez."""
        if self._guard is None:
            raise RuntimeError("guard tabloları bağlanmadı (PgTenantScope guard)")
        return self._guard

    @property
    def guard_profiles(self) -> PgProfileRepository:
        return self._guard_tables().profiles

    @property
    def guard_floor(self) -> PgFloorRepository:
        return self._guard_tables().floor

    @property
    def guard_activity(self) -> PgActivityRepository:
        return self._guard_tables().activity

    @property
    def guard_reader(self) -> PgGuardProfiles:
        """guard'ın dar okuması (studio asistan kaydı, KS adım 12): aynı işlemde."""
        return self._guard_tables().reader

    @property
    def evals(self) -> EvalStore:
        """Değerlendirme deposu bağlanmamış kapsam (ör. depo testleri): kullanmak hatadır, sessizce düşmez."""
        if self._evals is None:
            raise RuntimeError("değerlendirme deposu bağlanmadı (PgTenantScope evals)")
        return self._evals

    async def effective_limits(self) -> Mapping[Limit, int]:
        return await self._limits.effective(self._tenant_id)


class PgTenantScope:
    """Bileşimin kiracı işlemi (M6 K3): tek tenant_session (RLS + tek transaction) içinde modüllerin tabloları;
    her modül yalnızca kendi `*Unit` protokolünü görür."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession], defaults: Mapping[Limit, int],
                 jobs_client: JobsClient | None = None, *, audit: AuditFor, approvals: ApprovalsFor,
                 idempotency: IdempotencyFor, harness: HarnessTablesFor, knowledge: KnowledgeTablesFor,
                 connections: ConnectionsTablesFor, studio: StudioTablesFor,
                 conversations: ConversationsTablesFor, evals: EvalStoreFor | None = None,
                 marketplace: MarketplaceTablesFor | None = None, voice: VoiceTablesFor | None = None,
                 guard: GuardTablesFor | None = None) -> None:
        self._sessions, self._defaults, self._jobs_client = sessions, defaults, jobs_client
        self._marketplace, self._voice, self._guard = marketplace, voice, guard
        self._audit, self._approvals, self._evals = audit, approvals, evals
        self._idempotency, self._harness, self._knowledge = idempotency, harness, knowledge
        self._connections, self._studio, self._conversations = connections, studio, conversations

    @asynccontextmanager
    async def __call__(self, tenant_id: UUID) -> AsyncGenerator[PgTenantUnitOfWork]:
        async with tenant_session(self._sessions, tenant_id) as s:
            yield PgTenantUnitOfWork(s, tenant_id, self._defaults, self._jobs_client, audit=self._audit,
                                     approvals=self._approvals, idempotency=self._idempotency,
                                     harness=self._harness, knowledge=self._knowledge,
                                     connections=self._connections, studio=self._studio,
                                     conversations=self._conversations, evals=self._evals,
                                     marketplace=self._marketplace, voice=self._voice, guard=self._guard)


def tenant_scope(state: AppState) -> PgTenantScope:
    """Bileşimin kiracı kapsamı: iş kuyruğu, denetim kaydı ve onay platform sözleşmesinden (HS) enjekte edilir. Hazır
    ses bilgisi (`state.voice_presets`, GSS Y9) süreç açılışında bir kez okunur (portal); durumda yoksa (ops, betik)
    ses tabloları onsuz bağlanır ve görüşme sesi soruları hata verir (sessiz boş sonuç yok)."""
    presets = getattr(state, "voice_presets", None)
    return PgTenantScope(state.sessions, state.limit_defaults, state.jobs_client, audit=PgAuditLog,
                         approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables,
                         knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables,
                         conversations=PgConversationsTables, evals=PgEvalStore, marketplace=PgMarketplaceTables,
                         voice=PgVoiceTables if presets is None else partial(PgVoiceTables, presets=presets),
                         guard=PgGuardTables)
