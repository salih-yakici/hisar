"""Sahte kurum kapsamı (`PgTenantScope` karşılığı; apps/shared/wiring/transaction.py): `FakeWorld` bütün
modüllerin bellek içi durumunu tutar ve `TenantDirectory` + `TenantScope`'u sağlar; `_FakeUoW` kapsamın birimi,
depoları modüllerin sözleşme sahtelerinden (`tests/contracts/<modül>/fakes/`, ANAYASA §9 — sözleşme testleri bunları
gerçek uygulamayla yan yana koşar; ortak fikstür `tests/contracts/conftest.py`). Ayrıca portal uygulamasının kendi
portlarının sahteleri (gömme oturumu, servis yoklaması). DZ3 A1 öncesi `tests/portal_api/fakes.py`."""
from __future__ import annotations

from contextlib import asynccontextmanager
from copy import copy
from uuid import UUID, uuid4

from apps.shared.wiring.events import EVENT_SUBSCRIPTIONS
from hisar_core.identity import Role
from hisar_core.jobs import JobEvents
from hisar_core.limits import Limit
from modules.knowledge.contract import Collection, Document
from modules.platform.contract import DirectoryEntry, Tenant, TenantStatus, User
from modules.studio.contract import Assistant
from tests.contracts.connections.fakes import FakeApiConnections, FakeConnectionGroupRefs, FakeMcp, FakeToolRules
from tests.contracts.conversations.fakes import (
    FakeAttachments,
    FakeConversations,
    FakeFeedback,
    FakeProjectGroupRefs,
    FakeProjectPrompts,
    FakeProjects,
    FakeProjectShares,
    FakeQuestions,
)
from tests.contracts.core.fakes import (
    FakeJobs,
    FakeLimitStore,
)
from tests.contracts.evaluation.fakes import FakeEvalStore
from tests.contracts.guard.fakes import FakeFloor, FakeProfiles, GuardStore
from tests.contracts.harness.fakes import (
    FakeActions,
    FakeGeneratedFiles,
    FakeMemory,
    FakeRunStats,
    FakeTasks,
    FakeWebhooks,
    FakeWorkload,
)
from tests.contracts.knowledge.fakes import FakeCollectionGroupRefs, FakeCollections, FakeDocuments
from tests.contracts.platform.fakes import (
    FakeApprovals,
    FakeAudit,
    FakeBilling,
    FakeIdempotency,
    FakeLimitHistory,
    FakeSso,
    FakeTenantLogos,
    FakeTenants,
    FakeUsers,
)
from tests.contracts.studio.fakes import (
    FakeAgentSettings,
    FakeAssistantGroupRefs,
    FakeAssistants,
    FakeCatalogTemplates,
    FakeEmbeds,
    FakeGeneralAssistant,
    FakePublishRules,
    FakeSkills,
)
from tests.contracts.voice.fakes import FakeVoiceAccess

PLATFORM_LIMITS = {Limit.LOGIN_PER_MINUTE_PER_IP: 10, Limit.REQUEST_OUTPUT_TOKENS: 8000,
                   Limit.ARCHIVE_MAX_UNPACKED_BYTES: 1 << 20, Limit.ARCHIVE_MAX_MEMBERS: 100,
                   Limit.TEAM_TPM: 200000, Limit.TEAM_RPM: 300}


class FakeWorld:
    """Kiracılar + kullanıcılar + dizin: TenantDirectory ve TenantScope'u birlikte sağlar.

    Gerçek UoW gibi: kapsam hata ile çıkarsa o kapsamdaki yazımlar geri alınır.
    """

    def __init__(self) -> None:
        self.tenants: dict[UUID, Tenant] = {}
        self.users: dict[UUID, dict[str, User]] = {}
        self.conversations: dict[UUID, dict] = {}         # konuşma kimliği → {tenant, user, conv, messages}
        self.conversation_messages_max = 100
        self.requested_by: dict[UUID, str] = {}
        self.audit: list[tuple[UUID, str, str | None, dict]] = []
        self.audit_users: dict[int, UUID | None] = {}       # audit sırası → user_id (Y11)
        self.idempotency: dict[tuple[UUID, str, str], tuple[str, dict | None]] = {}
        self.keys_per_tenant = 50
        self.users_per_tenant = 50
        self.collections: dict[UUID, Collection] = {}
        self.documents: dict[UUID, Document] = {}
        self.document_sections: dict[UUID, list] = {}         # document_id → [(DocumentSection, acl_groups)]
        self.chunk_acl: dict[UUID, tuple[str, ...]] = {}      # collection_id → parçalardaki grup kopyası
        self.collections_per_tenant = 10
        self.documents_per_collection = 500
        self.document_max_bytes = 52428800
        self.team_ids: dict[UUID, str] = {}
        self.assistants: dict[UUID, tuple[UUID, Assistant]] = {}   # id → (tenant_id, asistan)
        self.assistants_per_tenant = 20
        self.jobs: list = []                     # kuyruğa giren işler (Jobs portu, H17)
        self.jobs_fail = False
        self.guardrail_rules_per_tenant = 30
        self.embeds: dict[tuple[UUID, UUID], object] = {}     # (tenant_id, asistan) → EmbedSettings
        # operatör şablonları (SK): (belge, sürüm, yayım zamanı, hedef kurumlar; None = herkes)
        self.catalog_templates: list[tuple[dict, int, object, frozenset | None]] = []
        self.mcp: dict[UUID, tuple[UUID, object]] = {}          # bağlantı → (tenant_id, McpConnection)
        self.mcp_connections_per_tenant = 10
        self.eval_cases: dict[tuple[UUID, UUID], list] = {}       # (tenant, asistan) → [EvalCase]
        self.eval_runs: dict[UUID, tuple[UUID, object, list]] = {}  # koşu → (tenant, EvalRun, set kopyası)
        self.eval_results: dict[UUID, list] = {}                   # koşu → [CaseResult]
        self.eval_cases_per_assistant = 100
        self.eval_passages: dict[UUID, list] = {}                  # tenant → [Passage] (knowledge `Library`)
        self.eval_runs_per_day = 10
        self.sso: dict[UUID, tuple] = {}                           # tenant → (SsoConfig, sır)
        self.sso_legacy_group_map: dict[UUID, dict[str, str]] = {}   # YT2 öncesi uygulamadaki SSO eşlemesi (geçiş)
        self.guard = GuardStore()                                  # guard tabloları (KS): profiller, taban

    def add_tenant(self, slug: str, status=TenantStatus.ACTIVE, requested_by: str | None = None) -> Tenant:
        t = Tenant(uuid4(), slug.title(), slug, status)
        self.tenants[t.id] = t
        self.users[t.id] = {}
        if requested_by:
            self.requested_by[t.id] = requested_by
        return t

    def add_user(self, tenant: Tenant, subject: str, role=Role.MEMBER, groups=(), email: str | None = None) -> User:
        u = User(uuid4(), tenant.id, subject, email or f"{subject}@test", role, tuple(groups))
        self.users[tenant.id][subject] = u
        return u

    # TenantDirectory
    async def by_org_alias(self, alias: str) -> DirectoryEntry | None:
        t = next((t for t in self.tenants.values() if t.slug == alias), None)
        return DirectoryEntry(t.id, t.slug, t.status) if t else None

    async def tenant_for_subject(self, subject: str) -> DirectoryEntry | None:
        """Üyelik users'tan (ADR-015); başvurular (pending/rejected) dahil değil."""
        for tid, users in self.users.items():
            t = self.tenants.get(tid)
            if subject in users and t and t.status in (TenantStatus.ACTIVE, TenantStatus.PROVISIONING,
                                                        TenantStatus.SUSPENDED):
                return DirectoryEntry(t.id, None, t.status)
        return None

    async def realm_slug_for_email(self, email: str) -> str | None:
        """Girişte kurum bulma (YT1): testler `realm_emails`e yazar; yoksa başvuru realm'i."""
        return getattr(self, "realm_emails", {}).get(email)

    async def sso_slug_for_email(self, email: str) -> str | None:
        return getattr(self, "sso_domains", {}).get(email.rsplit("@", 1)[-1])

    async def signup_for_subject(self, subject: str) -> DirectoryEntry | None:
        for tid in reversed(list(self.requested_by)):        # son başvuru
            if self.requested_by[tid] == subject:
                t = self.tenants[tid]
                return DirectoryEntry(t.id, t.slug, t.status)
        return None

    async def active_count(self) -> int:
        return sum(t.status is TenantStatus.ACTIVE for t in self.tenants.values())

    async def sample_passages(self, tenant_id, collection_ids, min_chars, limit):
        """knowledge `Library` (H19: değerlendirme sorusu önerisi): test pasajları olduğu gibi."""
        return list(self.eval_passages.get(tenant_id, []))[:limit]

    async def tenant_ids(self) -> list[UUID]:
        return [t.id for t in self.tenants.values()
                if t.status in (TenantStatus.ACTIVE, TenantStatus.PROVISIONING, TenantStatus.SUSPENDED)]

    # TenantScope — hata olursa yazımlar geri alınır (işlem semantiği)
    @asynccontextmanager
    async def __call__(self, tenant_id: UUID):
        snapshot = (dict(self.tenants), {k: dict(v) for k, v in self.users.items()},
                    dict(self.requested_by), list(self.audit), dict(self.team_ids),
                    dict(self.idempotency), dict(self.collections), dict(self.documents), dict(self.chunk_acl),
                    dict(self.assistants), dict(self.embeds), dict(self.mcp),
                    dict(self.eval_cases), dict(self.eval_runs), dict(self.eval_results),
                    {k: {**v, "messages": list(v["messages"])} for k, v in self.conversations.items()},
                    dict(self.sso), list(self.jobs))
        tasks = dict(self.__dict__.setdefault("agent_tasks", {}))
        zones = dict(self.__dict__.setdefault("timezones", {}))    # kurumun saat dilimi (tenants.timezone)
        guard = (dict(self.guard.profiles), dict(self.guard.floors))   # aynı nesnede geri alınır (tutanlar görür)
        projects = {name: {k: copy(row) for k, row in self.__dict__.setdefault(name, {}).items()}
                    for name in ("projects", "project_prompts", "project_shares")}      # aynı nesnede (KPA, PPY)
        try:
            yield _FakeUoW(self, tenant_id)
        except BaseException:
            self.agent_tasks, self.timezones = tasks, zones
            self.guard.profiles, self.guard.floors = guard
            for name, rows in projects.items():
                self.__dict__[name].clear()
                self.__dict__[name].update(rows)
            (self.tenants, self.users, self.requested_by, self.audit, self.team_ids,
             self.idempotency, self.collections, self.documents, self.chunk_acl, self.assistants,
             self.embeds, self.mcp, self.eval_cases, self.eval_runs, self.eval_results,
             self.conversations, self.sso, self.jobs) = snapshot
            raise


class _FakeUoW:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._tenant_id = world, tenant_id
        self.jobs = FakeJobs(world)
        self.events = JobEvents(self.jobs, EVENT_SUBSCRIPTIONS)
        self.users = FakeUsers(world, tenant_id)
        self.tenants = FakeTenants(world, tenant_id)
        self.tenant_logo = FakeTenantLogos(world, tenant_id)
        self.audit = FakeAudit(world, tenant_id)
        self.idempotency = FakeIdempotency(world, tenant_id)
        self.collections = FakeCollections(world, tenant_id)
        self.documents = FakeDocuments(world, tenant_id)
        self.assistants = FakeAssistants(world, tenant_id)
        self.group_references = (FakeAssistantGroupRefs(world, tenant_id), FakeCollectionGroupRefs(world, tenant_id),
                                 FakeConnectionGroupRefs(world, tenant_id), FakeProjectGroupRefs(world, tenant_id))
        self.voices = FakeVoiceAccess(world, tenant_id)
        self.guard_profiles, self.guard_floor = FakeProfiles(world.guard, tenant_id), FakeFloor(world.guard, tenant_id)
        self.embeds = FakeEmbeds(world, tenant_id)
        self.catalog_templates = FakeCatalogTemplates(world, tenant_id)
        self.mcp = FakeMcp(world, tenant_id)
        self.evals = FakeEvalStore(world, tenant_id)
        self.billing = FakeBilling(world, tenant_id)
        self.runs = FakeRunStats(world, tenant_id)
        self.conversations = FakeConversations(world, tenant_id)
        from hisar_core.config import INFRA_DIR
        from hisar_core.limits import LimitsService, load_defaults
        self.limits = LimitsService(load_defaults(INFRA_DIR / "limits.toml"), FakeLimitStore(world, tenant_id))
        self.limit_history = FakeLimitHistory(world, tenant_id)
        self.questions = FakeQuestions(world, tenant_id)
        self.sso = FakeSso(world, tenant_id)
        self.feedback = FakeFeedback(world, tenant_id)
        self.general_assistant = FakeGeneralAssistant(world, tenant_id)
        self.agent_settings = FakeAgentSettings(world, tenant_id)
        self.publish_rules = FakePublishRules(world, tenant_id)
        self.skills = FakeSkills(world, tenant_id)
        self.generated_files = FakeGeneratedFiles(world, tenant_id)
        self.attachments = FakeAttachments(world, tenant_id)
        self.projects = FakeProjects(world, tenant_id)     # kişisel projeler (KPA)
        self.project_prompts = FakeProjectPrompts(world, tenant_id)     # hazır prompt'lar (PPY)
        self.project_shares = FakeProjectShares(world, tenant_id)       # proje paylaşımları (PPY)
        self.webhooks = FakeWebhooks(world, tenant_id)
        self.memory = FakeMemory(world, tenant_id)
        self.tasks = FakeTasks(world, tenant_id)          # otonom görevler (OT O1)
        self.workload = FakeWorkload(world, tenant_id)    # asistanın süren işi (AR)
        self.actions = FakeActions(world, tenant_id)      # asistan işlemine dört göz (KK-B)
        self.tool_rules = FakeToolRules(world, tenant_id)
        self.api_connections = FakeApiConnections(world, tenant_id)
        # Onay (dört göz): platform sözleşmesinin sahtesi (tests/contracts/platform/fakes/)
        self.approvals = FakeApprovals(world.__dict__.setdefault("approvals", {}), tenant_id, self.jobs, self.audit,
                                       lambda: [(u.id, u.subject, u.email) for u in world.users.get(tenant_id, {}).values()
                                                if u.role in (Role.OWNER, Role.ADMIN)])

    async def effective_limits(self):
        budget = await self.limits.effective(self._tenant_id)            # KK: kurum sahibinin ayarı geri okunur
        return {**PLATFORM_LIMITS, Limit.USER_MONTHLY_TOKENS: budget[Limit.USER_MONTHLY_TOKENS],
                Limit.USER_BUDGET_WARN_PCT: budget[Limit.USER_BUDGET_WARN_PCT],
                Limit.VALUE_MINUTES_PER_RUN: budget[Limit.VALUE_MINUTES_PER_RUN], Limit.KEY_CREATE_PER_DAY: 10, Limit.KEYS_PER_TENANT: self._w.keys_per_tenant,
                Limit.INVITES_PER_DAY: 20, Limit.USERS_PER_TENANT: self._w.users_per_tenant,
                Limit.TENANT_ROLES_MAX: getattr(self._w, "tenant_roles_max", 50),
                Limit.TENANT_GROUPS_MAX: getattr(self._w, "tenant_groups_max", 200),
                Limit.ROLE_PERMISSIONS_MAX: getattr(self._w, "role_permissions_max", 59),
                Limit.GROUP_SSO_VALUES_MAX: getattr(self._w, "group_sso_values_max", 20),
                Limit.GROUP_SSO_RULES_MAX: getattr(self._w, "group_sso_rules_max", 5),
                Limit.GROUP_DEPTH_MAX: getattr(self._w, "group_depth_max", 4),
                Limit.RESOURCE_GROUPS_MAX: getattr(self._w, "resource_groups_max", 20),
                Limit.DELETED_RETENTION_DAYS: getattr(self._w, "deleted_retention_days", 30),
                Limit.VOICE_CALL_ANALYSIS: getattr(self._w, "voice_call_analysis", 1),   # GS K3: sonuç kartı uyarısı
                Limit.COLLECTIONS_PER_TENANT: self._w.collections_per_tenant,
                Limit.DOCUMENTS_PER_COLLECTION: self._w.documents_per_collection,
                Limit.DOCUMENT_MAX_BYTES: self._w.document_max_bytes, Limit.UPLOAD_PER_HOUR: 20,
                Limit.SEARCH_PER_MINUTE: 60, Limit.AGENT_CALLS_PER_MINUTE: 30,
                Limit.ASSISTANTS_PER_TENANT: self._w.assistants_per_tenant, Limit.TOOLS_PER_ASSISTANT: 6, Limit.SKILLS_PER_ASSISTANT: 20,
                Limit.ASSISTANT_PROMPT_MAX_CHARS: 20000,
                Limit.GUARDRAIL_RULES_PER_TENANT: self._w.guardrail_rules_per_tenant,
                Limit.MCP_CONNECTIONS_PER_TENANT: self._w.mcp_connections_per_tenant,
                Limit.SKILLS_PER_TENANT: self._w.__dict__.get("skills_per_tenant", 30),
                Limit.SKILL_BODY_MAX_CHARS: 20000, Limit.SKILL_FILES_MAX: 10, Limit.SKILL_TOTAL_MAX_BYTES: 262144,
                Limit.CHAT_ATTACHMENT_RAW_TTL_H: 24,
                Limit.EVAL_CASES_PER_ASSISTANT: self._w.eval_cases_per_assistant,
                Limit.EVAL_RUNS_PER_DAY: self._w.eval_runs_per_day, Limit.EVAL_REPEATS_MAX: 5,
                Limit.TASKS_PER_TENANT: getattr(self._w, "tasks_per_tenant", 20), Limit.TASK_RUNS_PER_DAY: 200,
                Limit.TASKS_PER_USER: getattr(self._w, "tasks_per_user", 5), Limit.TASK_APPROVAL_TTL_S: 86400,
                Limit.TASK_TRIGGERS_PER_HOUR: getattr(self._w, "task_triggers_per_hour", 60),
                Limit.TASK_FAILURES_TO_PAUSE: getattr(self._w, "task_failures_to_pause", 3),
                Limit.TASK_AUTO_WRITES_PER_RUN: 5, Limit.TASK_AUTO_WRITES_PER_DAY: 50, Limit.TASK_AUTO_DEDUPE_H: 24,
                Limit.TASK_AUTO_FAILURES_TO_LOWER: 3, Limit.TASK_AUTONOMY_MIN_SCORE: 95,
                Limit.TASK_AUTONOMY_MAX_UNSTABLE_PCT: 5, Limit.TASK_AUTONOMY_MIN_REPEATS: 3,
                Limit.TASK_AUTONOMY_EVAL_MAX_AGE_DAYS: 30, Limit.TASK_AUTONOMY_CASES_PER_TOOL: 3,
                Limit.TASK_FULL_MIN_DAYS: getattr(self._w, "task_full_min_days", 30),
                Limit.TASK_FULL_MIN_AUTO_WRITES: getattr(self._w, "task_full_min_auto_writes", 20),
                Limit.TOOL_CALL_TIMEOUT_S: 30, Limit.TASK_FULL_MAX_FAILURE_PCT: 2, Limit.TASK_FULL_MAX_LOWERINGS: 0, Limit.TASK_FULL_MIN_SCORE: 98,
                Limit.TASK_FULL_AUTONOMY_ALLOWED: getattr(self._w, "task_full_autonomy_allowed", 1),
                Limit.TASK_TPM: 20000, Limit.TASK_RUN_MAX_SPEND_CENTS: 0, Limit.TASK_MEMORY_ITEMS: 100,
                Limit.TASK_RESULT_EMAIL: 0,
                Limit.CONVERSATION_MESSAGES_MAX: self._w.conversation_messages_max,
                Limit.CONVERSATION_RETENTION_DAYS: 90,
                Limit.CONVERSATION_STEPS_CHARS: getattr(self._w, "conversation_steps_chars", 60000),     # KAY
                Limit.CHAT_ATTACHMENT_MAX_BYTES: 1 << 20, Limit.CHAT_ATTACHMENTS_PER_MESSAGE: 3,
                Limit.CHAT_ATTACHMENT_CHARS: getattr(self._w, "chat_attachment_chars", 60000),
                Limit.CHAT_ATTACHMENTS_PER_HOUR: 30,
                Limit.CHAT_MESSAGE_MAX_CHARS: getattr(self._w, "chat_message_max_chars", 60000),   # GSA (limits.toml)
                Limit.PROJECTS_PER_USER: getattr(self._w, "projects_per_user", 20),         # KPA (limits.toml)
                Limit.PROJECT_INSTRUCTIONS_CHARS: getattr(self._w, "project_instructions_chars", 20000),
                Limit.PROJECT_PROMPTS_MAX: getattr(self._w, "project_prompts_max", 20),     # PPY (limits.toml)
                Limit.PROJECT_SHARES_MAX: getattr(self._w, "project_shares_max", 50),       # PPY (limits.toml)
                Limit.PROJECT_SHARE_SEARCH_PER_MINUTE: getattr(self._w, "project_share_search_per_minute", 60),
                Limit.EVAL_MOCKS_PER_CASE: 10, Limit.EVAL_MOCK_BYTES_PER_CASE: 65536, Limit.EVAL_PATTERN_MAX_CHARS: 200,
                Limit.DELEGATES_PER_ASSISTANT: 3,
                Limit.MCP_PER_ASSISTANT: getattr(self._w, "mcp_per_assistant", 25), Limit.WEBHOOKS_PER_TENANT: 3, Limit.SANDBOX_DOMAINS_PER_TENANT: getattr(self._w, "sandbox_domains_max", 50),
                Limit.WEBHOOK_RETRIES: 6, Limit.TOOLS_SELECTED_PER_RUN: 8, Limit.TOOL_SELECT_MIN_SCORE: 30,
                Limit.DOCUMENT_RESULT_CHARS: 8000, Limit.CODE_OUTPUT_CHARS: 6000, Limit.ATTACHMENT_TOOL_RESERVE_TOKENS: 4000, Limit.MCP_SCHEMA_BUDGET_PCT: 50, Limit.SEARCH_TOOLS_RESULTS: 5,
                Limit.MCP_CATALOG_REFRESH_H: 24, Limit.TOOL_RULES_PER_TENANT: getattr(self._w, "tool_rules_max", 100),
                Limit.AGENT_TOOL_CALLS_PER_RUN: 15, Limit.AGENT_CALLS_PER_TOOL: 6, Limit.AGENT_EMPTY_RETRIES: 2, Limit.AGENT_FALLBACK_ENABLED: 1,
                Limit.CONTEXT_SUMMARY_TRIGGER_PCT: 70, Limit.CONTEXT_SUMMARY_KEEP_PCT: 40,
                Limit.CONTEXT_SUMMARY_TOKENS: 1500,
                Limit.MEMORY_ENABLED: 1, Limit.MEMORY_ITEMS_PER_SCOPE: 100, Limit.MEMORY_NOTE_CHARS: 500,
                Limit.MEMORY_RECALL_TOP_K: 5, Limit.MEMORY_MIN_SCORE_PCT: 30, Limit.MEMORY_RETENTION_DAYS: 365,
                Limit.SUBTASKS_PER_RUN: 0, Limit.RUN_TOKEN_BUDGET: 0, Limit.SUBTASK_OUTPUT_CHARS: 6000,
                Limit.PLAN_STEPS_PER_RUN: 8, Limit.PLAN_TIMEOUT_S: 600, Limit.PLAN_TOKEN_BUDGET: 200000,
                Limit.PLAN_ESCALATE_AFTER_CALLS: 3,
                Limit.API_OPERATIONS_PER_CONNECTION: getattr(self._w, "api_ops_max", 200),
                Limit.API_RESPONSE_MAX_BYTES: 262144, Limit.API_CALL_TIMEOUT_S: 20,
                # ARC: bağlantı sağlığı, KAY: koşu ayrıntısı; değer limits.toml varsayılanı ya da kurumun ayarı
                **{limit: budget[limit] for limit in (
                    Limit.CONNECTION_HEALTH_INTERVAL_MIN, Limit.CONNECTION_SLOW_MS,
                    Limit.CONNECTION_CHECK_TIMEOUT_S, Limit.CONNECTION_CHECKS_PER_HOUR,
                    Limit.RUN_DETAIL_ALLOWED, Limit.RUN_DETAIL_RETENTION_DAYS,
                    Limit.RUN_DETAIL_TEXT_CHARS, Limit.RUN_DETAIL_RUN_CHARS)},
                Limit.TENANT_LOGO_MAX_BYTES: budget[Limit.TENANT_LOGO_MAX_BYTES],       # IKK (limits.toml)
                **getattr(self._w, "limit_overrides", {}).get(self._tenant_id, {})}


class FakeEmbedSessionStore:
    def __init__(self) -> None:
        self.sessions: dict[str, tuple] = {}

    async def put(self, digest, session, ttl_s):
        self.sessions[digest] = (session, ttl_s)

    async def get(self, digest):
        hit = self.sessions.get(digest)
        return hit[0] if hit else None


class FakeServiceProbe:
    def __init__(self) -> None:
        self.state = {"gateway": (True, None), "search": (True, None), "agent": (False, None), "ingest": (True, 2)}

    async def check(self):
        return dict(self.state)


