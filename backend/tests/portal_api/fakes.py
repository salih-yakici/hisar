"""apps.portal_api port'larının bellek içi sahteleri (ANAYASA §9: port sözleşmesine uyar)."""
from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

from apps.portal_api.wiring.events import EVENT_SUBSCRIPTIONS
from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.jobs import JobEvents
from hisar_core.limits import Limit
from modules.knowledge.contract import Collection, Document
from modules.platform.contract import DirectoryEntry, Tenant, TenantStatus, User
from modules.studio.contract import Assistant
from tests.contracts.connections.fakes import FakeApiConnections, FakeConnectionGroupRefs, FakeMcp, FakeToolRules
from tests.contracts.core.fakes import (
    FakeJobs,
    FakeLimitStore,
    now,
    queued,
)
from tests.contracts.evaluation.fakes import FakeEvalStore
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
    FakeApiKeyGateway,
    FakeApprovals,
    FakeAudit,
    FakeBilling,
    FakeGuardrails,
    FakeIdempotency,
    FakeLimitHistory,
    FakeSso,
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
        self.guardrails: dict[UUID, tuple] = {}            # tenant_id → (ayarlar, applied_at)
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
                    dict(self.assistants), dict(self.guardrails), dict(self.embeds), dict(self.mcp),
                    dict(self.eval_cases), dict(self.eval_runs), dict(self.eval_results),
                    {k: {**v, "messages": list(v["messages"])} for k, v in self.conversations.items()},
                    dict(self.sso), list(self.jobs))
        tasks = dict(self.__dict__.setdefault("agent_tasks", {}))
        zones = dict(self.__dict__.setdefault("timezones", {}))    # kurumun saat dilimi (tenants.timezone)
        try:
            yield _FakeUoW(self, tenant_id)
        except BaseException:
            self.agent_tasks, self.timezones = tasks, zones
            (self.tenants, self.users, self.requested_by, self.audit, self.team_ids,
             self.idempotency, self.collections, self.documents, self.chunk_acl, self.assistants,
             self.guardrails, self.embeds, self.mcp, self.eval_cases, self.eval_runs, self.eval_results,
             self.conversations, self.sso, self.jobs) = snapshot
            raise


class _FakeUoW:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._tenant_id = world, tenant_id
        self.jobs = FakeJobs(world)
        self.events = JobEvents(self.jobs, EVENT_SUBSCRIPTIONS)
        self.users = FakeUsers(world, tenant_id)
        self.tenants = FakeTenants(world, tenant_id)
        self.audit = FakeAudit(world, tenant_id)
        self.idempotency = FakeIdempotency(world, tenant_id)
        self.collections = FakeCollections(world, tenant_id)
        self.documents = FakeDocuments(world, tenant_id)
        self.assistants = FakeAssistants(world, tenant_id)
        self.group_references = (FakeAssistantGroupRefs(world, tenant_id), FakeCollectionGroupRefs(world, tenant_id),
                                 FakeConnectionGroupRefs(world, tenant_id))
        self.voices = _FakeVoiceAccess(world, tenant_id)
        self.guardrails = FakeGuardrails(world, tenant_id)
        self.embeds = FakeEmbeds(world, tenant_id)
        self.catalog_templates = FakeCatalogTemplates(world, tenant_id)
        self.mcp = FakeMcp(world, tenant_id)
        self.evals = FakeEvalStore(world, tenant_id)
        self.billing = FakeBilling(world, tenant_id)
        self.runs = FakeRunStats(world, tenant_id)
        self.conversations = _FakeConversations(world, tenant_id)
        from hisar_core.config import INFRA_DIR
        from hisar_core.limits import LimitsService, load_defaults
        self.limits = LimitsService(load_defaults(INFRA_DIR / "limits.toml"), FakeLimitStore(world, tenant_id))
        self.limit_history = FakeLimitHistory(world, tenant_id)
        self.questions = _FakeQuestions(world, tenant_id)
        self.sso = FakeSso(world, tenant_id)
        self.feedback = _FakeFeedback(world, tenant_id)
        self.general_assistant = FakeGeneralAssistant(world, tenant_id)
        self.agent_settings = FakeAgentSettings(world, tenant_id)
        self.publish_rules = FakePublishRules(world, tenant_id)
        self.skills = FakeSkills(world, tenant_id)
        self.generated_files = FakeGeneratedFiles(world, tenant_id)
        self.attachments = _FakeAttachments(world, tenant_id)
        self.webhooks = FakeWebhooks(world, tenant_id)
        self.memory = FakeMemory(world, tenant_id)
        self.tasks = FakeTasks(world, tenant_id)          # otonom görevler (OT O1)
        self.workload = FakeWorkload(world, tenant_id)    # asistanın süren işi (AR)
        self.actions = FakeActions(world, tenant_id)      # asistan işlemine dört göz (KK-B)
        self.sandbox_domains = _FakeSandboxDomains(world, tenant_id)
        self.tool_rules = FakeToolRules(world, tenant_id)
        self.api_connections = FakeApiConnections(world, tenant_id)
        # Onay (dört göz): platform sözleşmesinin sahtesi (tests/contracts/platform/fakes.py)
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
                Limit.TASK_FULL_MAX_FAILURE_PCT: 2, Limit.TASK_FULL_MAX_LOWERINGS: 0, Limit.TASK_FULL_MIN_SCORE: 98,
                Limit.TASK_FULL_AUTONOMY_ALLOWED: getattr(self._w, "task_full_autonomy_allowed", 1),
                Limit.TASK_TPM: 20000, Limit.TASK_RUN_MAX_SPEND_CENTS: 0, Limit.TASK_MEMORY_ITEMS: 100,
                Limit.TASK_RESULT_EMAIL: 0,
                Limit.CONVERSATION_MESSAGES_MAX: self._w.conversation_messages_max,
                Limit.CONVERSATION_RETENTION_DAYS: 90,
                Limit.CHAT_ATTACHMENT_MAX_BYTES: 1 << 20, Limit.CHAT_ATTACHMENTS_PER_MESSAGE: 3,
                Limit.CHAT_ATTACHMENT_CHARS: getattr(self._w, "chat_attachment_chars", 60000),
                Limit.CHAT_ATTACHMENTS_PER_HOUR: 30,
                Limit.EVAL_MOCKS_PER_CASE: 10, Limit.EVAL_MOCK_BYTES_PER_CASE: 65536, Limit.EVAL_PATTERN_MAX_CHARS: 200,
                Limit.DELEGATES_PER_ASSISTANT: 3,
                Limit.MCP_PER_ASSISTANT: getattr(self._w, "mcp_per_assistant", 25), Limit.WEBHOOKS_PER_TENANT: 3, Limit.SANDBOX_DOMAINS_PER_TENANT: getattr(self._w, "sandbox_domains_max", 50),
                Limit.WEBHOOK_RETRIES: 6, Limit.TOOLS_SELECTED_PER_RUN: 8, Limit.TOOL_SELECT_MIN_SCORE: 30,
                Limit.MCP_CATALOG_REFRESH_H: 24, Limit.TOOL_RULES_PER_TENANT: getattr(self._w, "tool_rules_max", 100),
                Limit.AGENT_TOOL_CALLS_PER_RUN: 15, Limit.AGENT_CALLS_PER_TOOL: 6, Limit.AGENT_EMPTY_RETRIES: 2, Limit.AGENT_FALLBACK_ENABLED: 1,
                Limit.CONTEXT_SUMMARY_TRIGGER_PCT: 70, Limit.CONTEXT_SUMMARY_KEEP: 8, Limit.CONTEXT_SUMMARY_TOKENS: 1500,
                Limit.MEMORY_ENABLED: 1, Limit.MEMORY_ITEMS_PER_SCOPE: 100, Limit.MEMORY_NOTE_CHARS: 500,
                Limit.MEMORY_RECALL_TOP_K: 5, Limit.MEMORY_MIN_SCORE_PCT: 30, Limit.MEMORY_RETENTION_DAYS: 365,
                Limit.SUBTASKS_PER_RUN: 0, Limit.RUN_TOKEN_BUDGET: 0, Limit.SUBTASK_OUTPUT_CHARS: 6000,
                Limit.API_OPERATIONS_PER_CONNECTION: getattr(self._w, "api_ops_max", 200),
                Limit.API_RESPONSE_MAX_BYTES: 262144, Limit.API_CALL_TIMEOUT_S: 20,
                **getattr(self._w, "limit_overrides", {}).get(self._tenant_id, {})}


class FakeEmbedSessionStore:
    def __init__(self) -> None:
        self.sessions: dict[str, tuple] = {}

    async def put(self, digest, session, ttl_s):
        self.sessions[digest] = (session, ttl_s)

    async def get(self, digest):
        hit = self.sessions.get(digest)
        return hit[0] if hit else None


class _FakeVoiceAccess:
    """VoiceAccess (YT3 K9): testin koyduğu gruba kısıtlı sesler (`world.voice_groups`: kimlik → gruplar)."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def groups(self):
        return dict(self._w.__dict__.get("voice_groups", {}).get(self._t, {}))


class _FakeConversations:
    """Konuşma geçmişi (ADR-032): gerçek depo gibi kurum + kullanıcı süzgeçli."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self, user_id):
        return [e for e in self._w.conversations.values() if e["tenant"] == self._t and e["user"] == user_id]

    async def list(self, user_id, target, limit):
        rows = [e["conv"] for e in self._mine(user_id) if target is None or e["conv"].target == target]
        return sorted(rows, key=lambda c: c.updated_at, reverse=True)[:limit]

    async def get(self, user_id, conversation_id, lock=False):
        e = self._w.conversations.get(conversation_id)
        return e["conv"] if e and e["tenant"] == self._t and e["user"] == user_id else None

    async def messages(self, conversation_id, last=None):
        e = self._w.conversations.get(conversation_id)
        msgs = e["messages"] if e and e["tenant"] == self._t else []
        return msgs[-last:] if last else list(msgs)

    async def create(self, user_id, target, title, conversation_id=None):

        from modules.conversations.contract import Conversation
        now = datetime.now(UTC)
        conv = Conversation(conversation_id or uuid4(), target, title, 0, now, now)
        self._w.conversations[conv.id] = {"tenant": self._t, "user": user_id, "conv": conv, "messages": []}
        return conv

    async def summary(self, conversation_id):
        e = self._w.conversations.get(conversation_id)
        return e.get("summary") if e and e["tenant"] == self._t else None

    async def set_summary(self, conversation_id, text, upto_seq):
        e = self._w.conversations[conversation_id]
        if e.get("summary") is None or e["summary"][1] <= upto_seq:
            e["summary"] = (text, upto_seq)

    async def append(self, conversation, messages):
        from datetime import UTC, datetime
        e = self._w.conversations[conversation.id]
        base = e["conv"].message_count
        e["messages"] += [replace(m, seq=base + i) for i, m in enumerate(messages)]
        e["conv"] = replace(e["conv"], message_count=base + len(messages), updated_at=datetime.now(UTC))

    async def delete(self, user_id, conversation_id):
        if await self.get(user_id, conversation_id) is None:
            return False
        del self._w.conversations[conversation_id]
        return True

    async def delete_all(self, user_id):
        mine = [e["conv"].id for e in self._mine(user_id)]
        for cid in mine:
            del self._w.conversations[cid]
        return len(mine)


class _FakeFeedback:
    """FeedbackRepository (ADR-036): kurum + kullanıcı süzgeçli; konuşma silinince geri bildirim de yok (CASCADE)."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "feedback"):
            world.feedback = {}

    def _alive(self):
        return {k: v for k, v in self._w.feedback.items()
                if k[0] == self._t and k[1] in self._w.conversations}

    async def upsert(self, user_id, conversation_id, seq, target, fb, question, answer, sources):
        key = (self._t, conversation_id, seq, user_id)
        old = self._w.feedback.get(key)
        status = "none" if not fb.share else (
            old["status"] if old and old["status"] in ("accepted", "dismissed") else "pending")
        self._w.feedback[key] = {
            "id": old["id"] if old else uuid4(), "target": target, "rating": fb.rating, "reason": fb.reason,
            "note": fb.note, "shared": fb.share, "question": question if fb.share else None,
            "answer": answer if fb.share else None, "sources": sources if fb.share else [], "status": status,
            "created_at": old["created_at"] if old else now()}

    async def delete(self, user_id, conversation_id, seq):
        return self._w.feedback.pop((self._t, conversation_id, seq, user_id), None) is not None

    async def for_conversation(self, user_id, conversation_id):
        from modules.conversations.contract import Feedback
        return {k[2]: Feedback(k[2], v["rating"], v["reason"], v["note"], v["shared"], v["created_at"])
                for k, v in self._alive().items() if k[1] == conversation_id and k[3] == user_id}

    def _slug_of(self, target):
        if target.kind == "assistant":
            entry = self._w.assistants.get(target.id)
            return entry[1].slug if entry else None
        return "document-assistant" if target.kind == "collection" else "general-assistant"

    async def ratings_daily(self, slug, start, end, assistant_id=None):
        days: dict = {}
        for v in self._alive().values():
            if start <= v["created_at"] < end and self._slug_of(v["target"]) == slug:
                up, down = days.get(v["created_at"].date(), (0, 0))
                days[v["created_at"].date()] = (up + (v["rating"] == 1), down + (v["rating"] == -1))
        return [(d, u, n) for d, (u, n) in sorted(days.items())]

    async def satisfaction_by_slug(self, slug, start, end):
        from modules.conversations.contract import Satisfaction
        rows = [v for v in self._alive().values()
                if start <= v["created_at"] < end and self._slug_of(v["target"]) == slug]
        reasons: dict[str, int] = {}
        for v in rows:
            if v["rating"] == -1 and v["reason"]:
                reasons[v["reason"]] = reasons.get(v["reason"], 0) + 1
        return Satisfaction(sum(v["rating"] == 1 for v in rows), sum(v["rating"] == -1 for v in rows), reasons, 0)

    async def pending_candidates(self):
        return sum(1 for v in self._alive().values() if v["status"] == "pending")

    async def counts_by_slug(self, start, end, slugs):
        out: dict[str, tuple[int, int]] = {}
        for v in self._alive().values():
            if not start <= v["created_at"] < end:
                continue
            t = v["target"]
            if t.kind == "assistant":
                slug = slugs.get(t.id)
            else:
                slug = "document-assistant" if t.kind == "collection" else "general-assistant"
            if slug:
                up, down = out.get(slug, (0, 0))
                out[slug] = (up + (v["rating"] == 1), down + (v["rating"] == -1))
        return out

    async def satisfaction(self, assistant_id, start, end):
        from modules.conversations.contract import Satisfaction
        rows = [v for v in self._alive().values()
                if v["target"].kind == "assistant" and v["target"].id == assistant_id and start <= v["created_at"] < end]
        reasons: dict[str, int] = {}
        for v in rows:
            if v["rating"] == -1 and v["reason"]:
                reasons[v["reason"]] = reasons.get(v["reason"], 0) + 1
        pending = sum(1 for v in self._alive().values()
                      if v["target"].id == assistant_id and v["status"] == "pending")
        return Satisfaction(sum(v["rating"] == 1 for v in rows), sum(v["rating"] == -1 for v in rows), reasons,
                            pending)

    def _candidate(self, v):
        from modules.conversations.contract import Candidate
        return Candidate(v["id"], v["rating"], v["reason"], v["note"], v["question"] or "", v["answer"] or "",
                         v["sources"], v["status"], v["created_at"])

    async def candidates(self, assistant_id, limit):
        rows = [v for v in self._alive().values()
                if v["target"].kind == "assistant" and v["target"].id == assistant_id and v["status"] == "pending"]
        return [self._candidate(v) for v in sorted(rows, key=lambda v: v["rating"])][:limit]

    async def candidate(self, candidate_id, *, lock=False):
        for v in self._alive().values():
            if v["id"] == candidate_id and v["shared"]:
                return (v["target"].id if v["target"].kind == "assistant" else None), self._candidate(v)
        return None

    async def set_candidate_status(self, candidate_id, status):
        for v in self._alive().values():
            if v["id"] == candidate_id:
                v["status"] = status


class _FakeQuestions:
    """Soru konuları (ADR-033): kurum ayarı + yakalanan (maskeli) sorular + hazır konular."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        for name in ("question_settings", "captured_questions", "question_topics"):
            if not hasattr(world, name):
                setattr(world, name, {} if name != "captured_questions" else [])

    async def setting(self):
        return self._w.question_settings.get(self._t, (False, None, None, None))

    async def enabled(self):
        return (await self.setting())[0]

    async def set_enabled(self, enabled, actor):
        was, salt, _, _ = await self.setting()
        if enabled and not was:
            salt = f"{len(self._w.question_settings):032x}"
        self._w.question_settings[self._t] = (enabled, salt, actor, now())
        if not enabled:
            self._w.captured_questions[:] = [q for q in self._w.captured_questions if q[0] != self._t]
            self._w.question_topics.pop(self._t, None)

    async def capture(self, assistant_slug, person, question, not_found):
        self._w.captured_questions.append((self._t, assistant_slug, person, question, not_found))

    async def topics(self, assistant_slug):
        rows = self._w.question_topics.get(self._t, {}).get(assistant_slug, [])
        return rows, (now() if rows else None)

    async def all_topics(self, limit=30):
        rows = [{"assistant_slug": slug, **r} for slug, items in self._w.question_topics.get(self._t, {}).items()
                for r in items]
        return sorted(rows, key=lambda r: -r["questions"])[:limit]


class _FakeSandboxDomains:
    def __init__(self, world, tenant_id):
        self._w, self._t = world, tenant_id
        if not hasattr(world, "sandbox_domains"):
            world.sandbox_domains = {}

    async def list(self):
        return sorted((d for t, d in self._w.sandbox_domains.values() if t == self._t), key=lambda d: d.domain)

    async def add(self, domain, note, actor):

        from apps.portal_api.domain.sandbox_domains import SandboxDomain
        if any(d.domain == domain for d in await self.list()):
            raise AppError("sandbox_domain_exists", 409, "Bu alan adı listede zaten var")
        d = SandboxDomain(uuid4(), domain, note, actor, datetime.now(UTC))
        self._w.sandbox_domains[d.id] = (self._t, d)
        return d

    async def delete(self, domain_id):
        entry = self._w.sandbox_domains.get(domain_id)
        if entry is None or entry[0] != self._t:
            return None
        del self._w.sandbox_domains[domain_id]
        return entry[1].domain


class FakeEvalQueue:
    """Değerlendirme işleri (`world.jobs` üzerinde görünüm)."""

    def __init__(self, world: FakeWorld) -> None:
        self._w = world

    @property
    def jobs(self) -> list[tuple[UUID, UUID]]:
        return queued(self._w, "studio.eval", UUID, UUID)


class FakeAssistantGateway:
    """agent-service yerine: hangi anahtar/asistan/koleksiyonla çağrıldığını kaydeder.
    Yalnızca `valid` kümesindeki anahtarları kabul eder (silinmiş anahtar → invalid_api_key)."""

    def __init__(self, gateway: FakeApiKeyGateway) -> None:
        self._gateway = gateway
        self.calls: list[dict] = []
        self.down = False
        self.fail_mid_stream = False
        self.judge_reply = '{"verdict": "correct", "reason": "Süre doğru verilmiş."}'
        self.judge_replies: list[str] = []         # sırayla tüketilir, bitince judge_reply
        self.suggest_reply = ('[{"passage": 1, "question": "Yıllık izin kaç gün?", "answer": "On dört iş günü.", '
                              '"terms": ["on dört", "uydurma ifade"]}]')
        self.suggest_replies: list[str] = []

    async def ask(self, api_key, assistant, messages, metadata, system=None, temperature=None):
        from hisar_core.errors import AppError
        from modules.conversations.contract import ChatAnswer, ChatSource, ChatStep, ChatUsage

        if self.down:
            raise AppError("assistant_unavailable", 502, "kapalı")
        entry = self._gateway.chat_secrets.get(api_key)
        if entry is None or entry[0] not in self._gateway.keys:
            raise AppError("invalid_api_key", 401, "x")
        self.calls.append({"key": api_key, "assistant": assistant, "metadata": metadata,
                           "collection_ids": [UUID(c) for c in metadata.get("collection_ids", [])],
                           "messages": messages, "groups": entry[1], "system": system, "temperature": temperature})
        if system and system.startswith("Bir kurum asistanını değerlendirmek"):
            return ChatAnswer(self.suggest_replies.pop(0) if self.suggest_replies else self.suggest_reply, (), (),
                              ChatUsage(1500, 300))
        if assistant == "judge":
            return ChatAnswer(self.judge_replies.pop(0) if self.judge_replies else self.judge_reply, (), (),
                              ChatUsage(200, 20))
        if not assistant.startswith("assistant:"):
            return ChatAnswer("Merhaba!", (), (), ChatUsage(12, 3))
        if getattr(self, "next_answers", None):
            return self.next_answers.pop(0)
        return ChatAnswer("On dört gün [1].", (ChatSource(1, uuid4(), "izin.md", ("Madde 2",), 3),),
                          (ChatStep("search_documents", {"query": "yıllık izin"}, True),), ChatUsage(900, 40))

    async def stream(self, api_key, assistant, messages, metadata, system=None, temperature=None):
        """Gerçek akış gibi: önce adım, sonra kelime kelime metin, sonda yetkili cevap."""
        from modules.conversations.contract import ChatDelta, ChatProgress
        self.streams = getattr(self, "streams", 0) + 1
        answer = await self.ask(api_key, assistant, messages, metadata, system, temperature)
        if self.fail_mid_stream:
            yield ChatDelta("Yarım ")
            raise AppError("assistant_unavailable", 502, "kesildi")
        for step in answer.steps:
            yield ChatProgress(step)
        for word in answer.answer.split(" "):
            yield ChatDelta(word + " ")
        yield answer


class FakeModelGateway:
    """`ModelGateway` sahtesi: düz model çağrısını aynı sahte geçide yönlendirir (çağrılar tek listede)."""

    def __init__(self, assistants: FakeAssistantGateway) -> None:
        self._a = assistants

    async def ask(self, api_key, model, messages, system=None, temperature=None):
        return await self._a.ask(api_key, model, messages, {}, system, temperature)

    def stream(self, api_key, model, messages, system=None, temperature=None):
        return self._a.stream(api_key, model, messages, {}, system, temperature)


class FakeServiceProbe:
    def __init__(self) -> None:
        self.state = {"gateway": (True, None), "search": (True, None), "agent": (False, None), "ingest": (True, 2)}

    async def check(self):
        return dict(self.state)


class _FakeAttachments:
    """Sohbet ekleri (ADR-038): kurum + sahip süzgeçli; konuşma silinince düşer (CASCADE taklidi)."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "attachments"):
            world.attachments = {}

    def _alive(self):
        return {k: v for k, v in self._w.attachments.items()
                if v["tenant"] == self._t and (v["att"].conversation_id is None
                                               or v["att"].conversation_id in self._w.conversations)}

    async def create(self, user_id, filename, doc_type, content, truncated):
        from uuid import uuid4

        from modules.conversations.contract import Attachment
        att = Attachment(uuid4(), filename, doc_type, len(content), truncated, content, created_at=now())
        self._w.attachments[att.id] = {"tenant": self._t, "user": user_id, "att": att}
        return att

    async def pending(self, user_id, ids):
        alive = self._alive()
        return [alive[i]["att"] for i in ids
                if i in alive and alive[i]["user"] == user_id and alive[i]["att"].conversation_id is None]

    async def for_conversation(self, conversation_id):
        rows = [v["att"] for v in self._alive().values() if v["att"].conversation_id == conversation_id]
        return sorted(rows, key=lambda a: (a.message_seq, a.created_at))

    async def link(self, ids, conversation_id, seq):
        for i in ids:
            entry = self._w.attachments.get(i)
            if entry and entry["tenant"] == self._t and entry["att"].conversation_id is None:
                entry["att"] = replace(entry["att"], conversation_id=conversation_id, message_seq=seq)

    async def delete_pending(self, user_id, attachment_id):
        entry = self._alive().get(attachment_id)
        if entry is None or entry["user"] != user_id or entry["att"].conversation_id is not None:
            return False
        del self._w.attachments[attachment_id]
        return entry["att"].raw_key or True

    async def set_raw(self, attachment_id, key, ttl_h):
        from datetime import timedelta
        entry = self._w.attachments[attachment_id]
        entry["att"] = replace(entry["att"], raw_key=key, raw_expires_at=now() + timedelta(hours=ttl_h))


class FakeSandboxFiles:
    def __init__(self) -> None:
        self.raw, self.generated, self.deleted = {}, {}, []

    async def put_raw(self, key, data, content_type):
        self.raw[key] = data

    async def delete_raw(self, key):
        self.deleted.append(key)
        self.raw.pop(key, None)

    async def read_generated(self, key):
        return self.generated.get(key)
