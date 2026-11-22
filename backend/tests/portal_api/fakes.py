"""apps.portal_api port'larının bellek içi sahteleri (ANAYASA §9: port sözleşmesine uyar)."""
from __future__ import annotations

import secrets
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

from apps.portal_api.wiring.events import EVENT_SUBSCRIPTIONS
from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.jobs import JobEvents
from hisar_core.limits import Limit
from hisar_core.org_token import realm_of_slug
from modules.knowledge.contract import Collection, Document, DocumentStatus, acl_groups
from modules.platform.contract import DirectoryEntry, Tenant, TenantStatus, User
from modules.platform.domain.api_key import ApiKey
from modules.platform.domain.login import IdentityClaims, LoginState, LogoutClaims, SessionToken
from modules.platform.domain.roles import AccessSources, TenantGroup, TenantRole
from modules.platform.domain.session import SessionData
from modules.studio.contract import Assistant
from tests.contracts.evaluation.fakes import FakeEvalStore
from tests.contracts.platform.fakes import FakeApprovals

PLATFORM_LIMITS = {Limit.LOGIN_PER_MINUTE_PER_IP: 10, Limit.REQUEST_OUTPUT_TOKENS: 8000,
                   Limit.ARCHIVE_MAX_UNPACKED_BYTES: 1 << 20, Limit.ARCHIVE_MAX_MEMBERS: 100,
                   Limit.TEAM_TPM: 200000, Limit.TEAM_RPM: 300}


class FakeIdP:
    """Kod → kimlik eşlemesi. `issue` ile bir kod üretilir, Keycloak'ın döndüreceği kimliği taşır.

    `members` (FakeWorld) verilirse kurum üyesi kurumunun realm'inden girmiş gibi döner (YT1): realm, realm'in kurum
    iddiası ve izinler (Keycloak'taki sistem rolünün izinleri; `users.permissions` izdüşümü). Verilmezse ya da kişi
    üye değilse kimlik olduğu gibi (başvuru realm'i)."""

    def __init__(self, members: FakeWorld | None = None) -> None:
        self._codes: dict[str, tuple[IdentityClaims, str]] = {}
        self.authorized: list[tuple[LoginState, bool]] = []
        self._members = members

    def authorization_url(self, login: LoginState, register: bool, lang: str = "tr", login_hint: str | None = None,
                          idp_hint: str | None = None) -> str:
        self.authorized.append((login, register))
        self.lang, self.idp_hint = lang, idp_hint
        return f"https://idp.test/auth?state={login.state}&register={register}"

    def issue(self, claims: IdentityClaims, nonce: str) -> str:
        code = secrets.token_hex(8)
        self._codes[code] = (claims, nonce)
        return code

    async def exchange_code(self, code: str, login: LoginState) -> IdentityClaims:
        claims, nonce = self._codes.pop(code, (None, None))
        if claims is None or nonce != login.nonce:
            raise AppError("invalid_login_state", 400, "x")
        return await self._tenant_realm(claims)

    async def _tenant_realm(self, claims: IdentityClaims) -> IdentityClaims:
        if self._members is None or claims.realm:
            return claims
        entry = await self._members.tenant_for_subject(claims.subject)
        if entry is None:
            return claims
        user = self._members.users[entry.tenant_id][claims.subject]
        return replace(claims, realm=realm_of_slug(self._members.tenants[entry.tenant_id].slug),
                       tenant_id=str(entry.tenant_id), permissions=tuple(sorted(user.effective_permissions)),
                       refresh_token=f"rt-{claims.subject}")

    async def session_token(self, refresh_token: str) -> SessionToken:
        """Kurum belirteci: kişinin güncel izinleriyle (Keycloak'taki rol değişikliği yenilemede gelir)."""
        subject = refresh_token.removeprefix("rt-")
        entry = await self._members.tenant_for_subject(subject) if self._members else None
        if entry is None:
            raise AppError("not_authenticated", 401, "Oturum sona erdi")
        user = self._members.users[entry.tenant_id][subject]
        return SessionToken(f"org-{subject}", 300, refresh_token, tuple(sorted(user.effective_permissions)))

    def logout_url(self, id_token_hint: str | None) -> str:
        return "https://idp.test/logout" + (f"?id_token_hint={id_token_hint}" if id_token_hint else "")

    async def verify_logout_token(self, token: str) -> LogoutClaims:
        """Test token'ı: 'sid:<x>' ya da 'sub:<x>'; başka her şey geçersiz."""
        kind, _, value = token.partition(":")
        if kind == "sid" and value:
            return LogoutClaims(None, value)
        if kind == "sub" and value:
            return LogoutClaims(value, None)
        raise AppError("invalid_login_state", 400, "x")


class FakeSessionStore:
    def __init__(self) -> None:
        self.data: dict[str, SessionData] = {}
        self.org_tokens = {}

    async def create(self, data: SessionData) -> str:
        sid = secrets.token_urlsafe(16)
        self.data[sid] = data
        return sid

    async def get(self, session_id: str) -> SessionData | None:
        return self.data.get(session_id)

    async def delete(self, session_id: str) -> None:
        self.data.pop(session_id, None)
        self.org_tokens.pop(session_id, None)

    async def revoke(self, *, idp_session_id: str | None = None, subject: str | None = None) -> list[SessionData]:
        doomed = [sid for sid, d in self.data.items()
                  if (idp_session_id and d.idp_session_id == idp_session_id) or (subject and d.subject == subject)]
        for sid in doomed:
            self.org_tokens.pop(sid, None)
        return [self.data.pop(sid) for sid in doomed]

    async def refreshed(self, session_id: str, data: SessionData) -> None:
        if session_id in self.data:
            self.data[session_id] = data

    async def org_token(self, session_id: str) -> str | None:
        return self.org_tokens.get(session_id)

    async def put_org_token(self, session_id: str, token: str, ttl_s: int) -> None:
        self.org_tokens[session_id] = token

    async def put_renewal(self, secret: str, session_id: str, ttl_s: int) -> bool:
        self.__dict__.setdefault("renewals", {})[secret] = session_id
        return True

    async def renewal_session(self, secret: str) -> str | None:
        return self.__dict__.get("renewals", {}).get(secret)


class FakeLoginStateStore:
    def __init__(self) -> None:
        self.data: dict[str, LoginState] = {}

    async def put(self, login: LoginState) -> None:
        self.data[login.state] = login

    async def pop(self, state: str) -> LoginState | None:
        return self.data.pop(state, None)


class FakeRateLimiter:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    async def hit(self, bucket: str, limit: int, window_s: int) -> bool:
        self.counts[bucket] = self.counts.get(bucket, 0) + 1
        return self.counts[bucket] <= limit

    async def used(self, bucket: str) -> int:
        return self.counts.get(bucket, 0)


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
        try:
            yield _FakeUoW(self, tenant_id)
        except BaseException:
            self.agent_tasks = tasks
            (self.tenants, self.users, self.requested_by, self.audit, self.team_ids,
             self.idempotency, self.collections, self.documents, self.chunk_acl, self.assistants,
             self.guardrails, self.embeds, self.mcp, self.eval_cases, self.eval_runs, self.eval_results,
             self.conversations, self.sso, self.jobs) = snapshot
            raise


class _FakeMemory:
    """Kullanıcı ve asistan belleği (AM5): kapsam (önek) → anahtar → not."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._notes = world.__dict__.setdefault("memory_notes", {})
        self._off = world.__dict__.setdefault("memory_off", {})

    async def notes(self, prefix, limit):
        return [(k, v, datetime.now(UTC)) for k, v in self._notes.get(prefix, {}).items()][:limit]

    async def notes_under(self, root, limit):
        return [(p.removeprefix(f"{root}."), k, v, datetime.now(UTC), "Asistan") for p, notes in self._notes.items()
                if p.startswith(f"{root}.") for k, v in notes.items()][:limit]

    async def forget_under(self, root):
        removed = 0
        for p, notes in self._notes.items():
            if p.startswith(f"{root}."):
                removed += len(notes)
                notes.clear()
        return removed

    async def edit(self, prefix, key, note):
        if key not in self._notes.get(prefix, {}):
            return 0
        self._notes[prefix][key] = note
        return 1

    async def forget(self, prefix, key=None):
        notes = self._notes.get(prefix, {})
        if key is None:
            count = len(notes)
            notes.clear()
            return count
        return 1 if notes.pop(key, None) is not None else 0

    async def is_off(self, prefix, key):
        return self._off.get(prefix, False)

    async def set_off(self, prefix, key, off):
        self._off[prefix] = off


class _FakeTasks:
    """TaskRepository (OT O1): görevler `agent_tasks`, koşuları `task_runs` (görev, durum, zaman, koşu kimliği)."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _all(self):
        return self._w.__dict__.setdefault("agent_tasks", {})

    def _mine(self):
        return {i: t for i, (tid, t) in self._all().items() if tid == self._t}

    async def all(self):
        return sorted(self._mine().values(), key=lambda t: t.created_at)

    async def get(self, task_id):
        return self._mine().get(task_id)

    async def create(self, draft, owner_subject):
        from modules.harness.domain.tasks import AgentTask
        task = AgentTask(uuid4(), draft.name, draft.assistant_id, draft.instructions, draft.cron, owner_subject,
                         draft.notify, True, None, None, None, _now(), draft.level,
                         email_result=draft.email_result)
        self._all()[task.id] = (self._t, task)
        return task

    async def update(self, task_id, draft):
        from dataclasses import replace
        if task_id not in self._mine():
            return None
        task = replace(self._mine()[task_id], name=draft.name, assistant_id=draft.assistant_id,
                       instructions=draft.instructions, cron=draft.cron, notify=draft.notify, level=draft.level,
                       email_result=draft.email_result)
        self._all()[task_id] = (self._t, task)
        return task

    async def delete(self, task_id):
        if task_id in self._mine():
            del self._all()[task_id]

    async def autonomy_history(self, task_id, days):
        """(kademe 3'e çıkış, iniş, onaysız yazma, başarısız): testler `world.autonomy_history` ile verir."""
        from datetime import timedelta
        default = (_now() - timedelta(days=60), 0, 50, 0)
        return self._w.__dict__.get("autonomy_history", {}).get(task_id, default)

    async def full_autonomy(self):
        return self._w.__dict__.get("full_autonomy", {}).get(self._t, False)

    async def set_full_autonomy(self, on, actor):
        self._w.__dict__.setdefault("full_autonomy", {})[self._t] = on

    async def memory(self, task_id):
        return list(self._w.__dict__.get("task_memory", {}).get(task_id, []))

    async def forget(self, task_id, key=None):
        rows = self._w.__dict__.setdefault("task_memory", {}).get(task_id, [])
        keep = [r for r in rows if key is not None and r[0] != key]
        self._w.task_memory[task_id] = keep
        return len(rows) - len(keep)

    async def weekly(self, owner_subject):
        rows = self._w.__dict__.get("task_weekly", {}).get(self._t, [])
        return [r for r in rows if owner_subject is None or r[0] == owner_subject]

    async def reset_thread(self, task_id, runs=False):
        self._w.__dict__.setdefault("reset_threads", []).append(task_id)

    async def set_level(self, task_id, level, lowered_reason=None):
        from dataclasses import replace
        self._all()[task_id] = (self._t, replace(self._mine()[task_id], level=level, lowered_reason=lowered_reason))

    async def set_enabled(self, task_id, enabled, reason):
        from dataclasses import replace
        self._all()[task_id] = (self._t, replace(self._mine()[task_id], enabled=enabled,
                                                 paused_reason=None if enabled else reason))
        # gerçek SQL gibi: açılış / durdurma güncelleme zamanıdır, hata serisi ondan sonraki koşularla sayılır
        self._w.__dict__.setdefault("task_reset_at", {})[task_id] = len(self._runs(task_id))

    async def record_fire(self, task_id, run_id):
        from dataclasses import replace
        self._all()[task_id] = (self._t, replace(self._mine()[task_id], last_run_id=run_id, last_run_at=_now()))

    async def count(self):
        return len(self._mine())

    def _runs(self, task_id=None):
        return [r for r in self._w.__dict__.setdefault("task_runs", [])
                if r["tenant"] == self._t and (task_id is None or r["task"] == task_id)]

    async def recent_statuses(self, task_id, n):
        since = self._w.__dict__.get("task_reset_at", {}).get(task_id, 0)
        return [r["status"] for r in reversed(self._runs(task_id)[since:])][:n]

    async def runs_today(self, timezone):
        return len(self._runs())

    async def set_trigger(self, task_id, secret_enc, url_hash):
        from dataclasses import replace
        trigger = "signed" if secret_enc else "secret_url" if url_hash else "none"
        self._w.__dict__.setdefault("task_triggers", {})[task_id] = (secret_enc, url_hash)
        self._all()[task_id] = (self._t, replace(self._mine()[task_id], trigger=trigger))

    async def trigger_credentials(self, task_id):
        if task_id not in self._mine():
            return None, None
        return self._w.__dict__.get("task_triggers", {}).get(task_id, (None, None))

    async def count_owned(self, owner_subject):
        return sum(1 for t in self._mine().values() if t.owner_subject == owner_subject)

    async def awaiting(self, owner_subject):
        from modules.harness.domain.tasks import TaskApproval
        out = []
        for r in self._runs():
            task = self._mine().get(r["task"])
            if task and r["status"] == "interrupted" and r.get("action") and (
                    owner_subject is None or task.owner_subject == owner_subject):
                out.append(TaskApproval(r["id"], task.id, task.name, r["action"], r["at"]))
        return out

    def _events(self):
        return self._w.__dict__.setdefault("task_events", {})

    async def add_event(self, task_id, body, idempotency_key):
        for eid, (tid, task, _body, key) in self._events().items():
            if tid == self._t and task == task_id and key and key == idempotency_key:
                return eid, False
        eid = uuid4()
        self._events()[eid] = (self._t, task_id, body, idempotency_key)
        return eid, True

    async def event(self, event_id):
        hit = self._events().get(event_id)
        return hit[2] if hit and hit[0] == self._t else None

    async def run_answer(self, task_id, run_id):
        return next((r.get("answer") for r in self._runs(task_id) if r["id"] == run_id and r["status"] == "success"),
                    None)

    async def run_record(self, task_id, run_id):
        return self._w.__dict__.get("task_run_records", {}).get((task_id, run_id))

    async def history(self, task_id, limit):
        from modules.harness.domain.tasks import TaskRun
        return [TaskRun(r["id"], r["status"], r["at"], None, r.get("answer"), None, 0)
                for r in reversed(self._runs(task_id))][:limit]


class _FakeActions:
    """ActionApprovalRepository (KK-B): `world.actions` (kiracı) → işlem kimliği → FourEyesAction."""

    def __init__(self, world, tenant_id) -> None:
        self._rows = world.__dict__.setdefault("actions", {}).setdefault(tenant_id, {})
        self._rows_w = world.__dict__.setdefault("write_counts", {}).setdefault(tenant_id, {})

    async def get(self, action_id, *, lock=False):
        return self._rows.get(action_id)

    async def set_request(self, action_id, request_id):
        from dataclasses import replace
        self._rows[action_id] = replace(self._rows[action_id], second_request=request_id)

    async def write_counts(self, start, end):
        return self._rows_w.get("writes", {}), self._rows_w.get("auto", 0)

    async def approve_second(self, action_id, by):
        from dataclasses import replace
        from datetime import UTC, datetime
        self._rows[action_id] = replace(self._rows[action_id], second_by=by, second_at=datetime.now(UTC))


class _FakeWorkload:
    """AssistantWorkload (AR): süren koşular `busy_runs` (kiracı, kısa ad) → sayı; görevler sahte görev deposundan."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    def _busy(self):
        return self._w.__dict__.setdefault("busy_runs", {})

    async def busy_runs(self, slug):
        return self._busy().get((self._t, slug), 0)

    async def cancel_runs(self, slug):
        return self._busy().pop((self._t, slug), 0)

    async def tasks_for(self, assistant_id):
        return sum(1 for tid, t in self._w.__dict__.get("agent_tasks", {}).values()
                   if tid == self._t and t.assistant_id == assistant_id)

    async def api_calls(self, slug, days):
        return self._w.__dict__.get("api_calls", {}).get((self._t, slug), 0)


class FakeTaskScheduler:
    """DBOS zamanlayıcısı yerine: görev → (cron, durum); tetiklenenler."""

    def __init__(self) -> None:
        self.schedules: dict = {}
        self.triggered: list = []
        self.broken = False

    async def create(self, tenant_id, task_id, cron, timezone):
        if self.broken:
            raise AppError("task_schedule_invalid", 422, "x")
        self.schedules[task_id] = {"tenant": tenant_id, "cron": cron, "status": "ACTIVE", "timezone": timezone}

    async def replace(self, tenant_id, task_id, cron, enabled, timezone):
        self.schedules[task_id] = {"tenant": tenant_id, "cron": cron, "status": "ACTIVE" if enabled else "PAUSED",
                                   "timezone": timezone}

    async def pause(self, task_id):
        self.schedules[task_id]["status"] = "PAUSED"

    async def resume(self, task_id):
        self.schedules[task_id]["status"] = "ACTIVE"

    async def delete(self, task_id):
        self.schedules.pop(task_id, None)

    async def trigger(self, task_id):
        self.triggered.append(task_id)


class _FakeUoW:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._tenant_id = world, tenant_id
        self.jobs = FakeJobs(world)
        self.events = JobEvents(self.jobs, EVENT_SUBSCRIPTIONS)
        self.users = _FakeUsers(world, tenant_id)
        self.tenants = _FakeTenants(world, tenant_id)
        self.audit = _FakeAudit(world, tenant_id)
        self.idempotency = _FakeIdempotency(world, tenant_id)
        self.collections = _FakeCollections(world, tenant_id)
        self.documents = _FakeDocuments(world, tenant_id)
        self.assistants = _FakeAssistants(world, tenant_id)
        self.group_references = (_FakeAssistantGroupRefs(world, tenant_id), _FakeCollectionGroupRefs(world, tenant_id),
                                 _FakeConnectionGroupRefs(world, tenant_id))
        self.voices = _FakeVoiceAccess(world, tenant_id)
        self.guardrails = _FakeGuardrails(world, tenant_id)
        self.embeds = _FakeEmbeds(world, tenant_id)
        self.catalog_templates = _FakeCatalogTemplates(world, tenant_id)
        self.mcp = _FakeMcp(world, tenant_id)
        self.evals = FakeEvalStore(world, tenant_id)
        self.billing = _FakeBilling(world, tenant_id)
        self.runs = _FakeRuns(world, tenant_id)
        self.conversations = _FakeConversations(world, tenant_id)
        from hisar_core.config import INFRA_DIR
        from hisar_core.limits import LimitsService, load_defaults
        self.limits = LimitsService(load_defaults(INFRA_DIR / "limits.toml"), _FakeLimitStore(world, tenant_id))
        self.limit_history = _FakeLimitHistory(world, tenant_id)
        self.questions = _FakeQuestions(world, tenant_id)
        self.sso = _FakeSso(world, tenant_id)
        self.feedback = _FakeFeedback(world, tenant_id)
        self.general_assistant = _FakeGeneralAssistant(world, tenant_id)
        self.agent_settings = _FakeAgentSettings(world, tenant_id)
        self.publish_rules = _FakePublishRules(world, tenant_id)
        self.skills = _FakeSkills(world, tenant_id)
        self.generated_files = _FakeGeneratedFiles(world, tenant_id)
        self.attachments = _FakeAttachments(world, tenant_id)
        self.webhooks = _FakeWebhooks(world, tenant_id)
        self.memory = _FakeMemory(world, tenant_id)
        self.tasks = _FakeTasks(world, tenant_id)          # otonom görevler (OT O1)
        self.workload = _FakeWorkload(world, tenant_id)    # asistanın süren işi (AR)
        self.actions = _FakeActions(world, tenant_id)      # asistan işlemine dört göz (KK-B)
        self.sandbox_domains = _FakeSandboxDomains(world, tenant_id)
        self.tool_rules = _FakeToolRules(world, tenant_id)
        self.api_connections = _FakeApiConnections(world, tenant_id)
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


class _FakeGuardrails:
    """GuardrailRepository: kiracı başına tek satır (RLS gibi süzülü)."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def get(self):
        return self._w.guardrails.get(self._t)

    async def save(self, settings, pack_version, updated_by):
        applied = _now()
        self._w.guardrails[self._t] = (settings, applied)
        return applied


class _FakeCatalogTemplates:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def published(self):
        return [(d, v, at) for d, v, at, audience in self._w.catalog_templates if audience is None or self._t in audience]


class _FakeEmbeds:
    """EmbedRepository: bileşik FK gibi yalnızca kiracının asistanına yazar."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def get(self, assistant_id):
        from modules.studio.contract import EmbedSettings
        return self._w.embeds.get((self._t, assistant_id), EmbedSettings())

    async def save(self, assistant_id, settings):
        owner = self._w.assistants.get(assistant_id)
        assert owner and owner[0] == self._t, "bileşik FK: başka kiracının asistanı"
        self._w.embeds[(self._t, assistant_id)] = settings


class _FakeMcp:
    """McpRepository: RLS gibi kiracıya süzülü; kısa ad kiracıda benzersiz."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self):
        return {i: c for i, (t, c) in self._w.mcp.items() if t == self._t}

    async def list(self):
        return sorted(self._mine().values(), key=lambda c: c.created_at)

    async def get(self, connection_id):
        return self._mine().get(connection_id)

    async def create(self, slug, name, catalog_slug, url, hosting, server_name, created_by, context=None,
                     kind="mcp", identity_mode="tenant", user_server_name=None, auth=None):
        from modules.connections.contract import McpConnection
        if any(c.slug == slug for c in self._mine().values()):
            raise AppError("mcp_connection_exists", 409, "x")
        c = McpConnection(uuid4(), slug, name, catalog_slug, url, hosting, "pending", None, None, server_name,
                          (), _now(), None, (), context, kind, identity_mode, None, user_server_name,
                          provision_status="provisioning")
        self._w.mcp[c.id] = (self._t, c)
        self._w.__dict__.setdefault("mcp_provision", {})[c.id] = (auth, None)
        return c.id

    # açılış saga'sı (DZ3 A3): kimlik türü ve şifreli sır yalnızca açılış süresince
    async def set_provision_secret(self, connection_id, secret_enc):
        auth, _ = self._w.mcp_provision[connection_id]
        self._w.mcp_provision[connection_id] = (auth, secret_enc)

    async def provision_secret(self, connection_id):
        return self._w.__dict__.get("mcp_provision", {}).get(connection_id, (None, None)) \
            if connection_id in self._mine() else (None, None)

    async def set_servers(self, connection_id, server_id, user_server_id):
        from dataclasses import replace
        t, c = self._w.mcp[connection_id]
        self._w.mcp[connection_id] = (t, replace(c, server_id=server_id, user_server_id=user_server_id))

    async def set_provision_status(self, connection_id, status):
        from dataclasses import replace
        t, c = self._w.mcp[connection_id]
        self._w.mcp[connection_id] = (t, replace(c, provision_status=status))
        auth, _ = self._w.mcp_provision.get(connection_id, (None, None))
        self._w.mcp_provision[connection_id] = (auth, None)

    async def set_catalog_subject(self, connection_id, subject):
        from dataclasses import replace
        t, c = self._w.mcp[connection_id]
        self._w.mcp[connection_id] = (t, replace(c, catalog_subject=subject))

    async def save_oauth_client(self, connection_id, client):
        self._w.__dict__.setdefault("mcp_oauth", {})[connection_id] = client

    async def oauth_client(self, connection_id):
        return self._w.__dict__.get("mcp_oauth", {}).get(connection_id) if connection_id in self._mine() else None

    def _links(self):
        return self._w.__dict__.setdefault("mcp_links", {})        # (kiracı, bağlantı, kimlik) → zaman

    async def link_user(self, connection_id, subject):
        self._links()[(self._t, connection_id, subject)] = _now()

    async def unlink_user(self, connection_id, subject):
        self._links().pop((self._t, connection_id, subject), None)

    async def linked_users(self, connection_id):
        return [s for (t, c, s) in self._links() if t == self._t and c == connection_id]

    async def link_counts(self):
        out: dict = {}
        for t, c, _ in self._links():
            if t == self._t:
                out[c] = out.get(c, 0) + 1
        return out

    async def links_of(self, subject):
        return {c: at for (t, c, s), at in self._links().items() if t == self._t and s == subject}

    async def unlink_everywhere(self, subject):
        for key in [k for k in self._links() if k[0] == self._t and k[2] == subject]:
            del self._links()[key]

    async def set_status(self, connection_id, status, note):
        from dataclasses import replace
        t, c = self._w.mcp[connection_id]
        self._w.mcp[connection_id] = (t, replace(c, status=status, review_note=note, reviewed_at=_now()))

    async def set_allowed_groups(self, connection_id, groups):
        from dataclasses import replace
        t, c = self._w.mcp[connection_id]
        self._w.mcp[connection_id] = (t, replace(c, allowed_groups=tuple(groups)))

    async def set_note(self, connection_id, note):
        from dataclasses import replace
        t, c = self._w.mcp[connection_id]
        self._w.mcp[connection_id] = (t, replace(c, review_note=note))

    async def set_context(self, connection_id, context):
        from dataclasses import replace
        t, c = self._w.mcp[connection_id]
        self._w.mcp[connection_id] = (t, replace(c, context=context))

    async def set_tools(self, connection_id, tools, write_tools=()):
        from dataclasses import replace
        t, c = self._w.mcp[connection_id]
        self._w.mcp[connection_id] = (t, replace(c, enabled_tools=tuple(tools), write_tools=tuple(write_tools)))

    async def delete(self, connection_id):
        if connection_id in self._mine():
            del self._w.mcp[connection_id]
            self._w.__dict__.setdefault("mcp_catalog", {}).pop(connection_id, None)

    async def save_catalog(self, connection_id, tools):
        self._w.__dict__.setdefault("mcp_catalog", {})[connection_id] = list(tools)
        return len(tools)

    async def reset_embeddings(self, connection_id):
        self._w.__dict__.setdefault("mcp_reembed", []).append(connection_id)

    async def catalog_age_h(self, connection_id):
        return 0.0 if connection_id in self._w.__dict__.get("mcp_catalog", {}) else None

    async def catalog(self, connection_id):
        return list(self._w.__dict__.get("mcp_catalog", {}).get(connection_id, []))


class FakeMcpGateway:
    """LiteLLM MCP geçidi yerine: sunucular, araçları ve takım izinleri."""

    def __init__(self) -> None:
        from modules.connections.contract import McpTool
        self.servers: dict[str, dict] = {}                      # server_id → {name, url, auth, secret}
        self.team_permissions: dict[str, dict] = {}
        self.tools = [McpTool("izin_bakiyesi", "İzin bakiyesi", "Kalan izin", True),
                      McpTool("izin_talebi_olustur", "İzin talebi", "Talep oluşturur", False)]
        self.unreachable = False

    async def create_server(self, server_id, server_name, url, auth, secret, description):
        """LiteLLM gibi: çağıranın kimliğiyle; aynı kimlik yeniden gelirse kayıt değişmez (idempotent, DZ3 A3)."""
        if getattr(self, "down", False):
            raise AppError("gateway_unavailable", 502, "x")
        self.servers.setdefault(server_id, {"name": server_name, "url": url, "auth": auth, "secret": secret})

    async def update_credentials(self, server_id, server_name, url, auth, secret, description):
        self.servers[server_id] |= {"auth": auth, "secret": secret}

    async def delete_server(self, server_id):
        self.servers.pop(server_id, None)

    async def list_tools(self, server_name):
        if self.unreachable:
            raise AppError("mcp_unreachable", 502, "x")
        if getattr(self, "auth_failed", False):
            raise AppError("mcp_auth_failed", 502, "x")
        return list(self.tools)

    async def set_team_permissions(self, team_id, permissions):
        self.team_permissions[team_id] = dict(permissions)

    # ADR-072: kullanıcı başına OAuth sunucusu ve belirteçler (server_id, kimlik) → belirteç
    async def create_oauth_server(self, server_id, server_name, url, client, secret, description):
        if getattr(self, "down", False):
            raise AppError("gateway_unavailable", 502, "x")
        self.servers.setdefault(server_id, {"name": server_name, "url": url, "auth": "oauth2", "client": client,
                                            "secret": secret})

    async def store_user_token(self, server_id, subject, tokens):
        self.__dict__.setdefault("user_tokens", {})[(server_id, subject)] = tokens

    async def delete_user_token(self, server_id, subject):
        self.__dict__.setdefault("user_tokens", {}).pop((server_id, subject), None)
        self.__dict__.setdefault("revoked", []).append((server_id, subject))

    async def list_tools_as(self, server_name, server_id, subject):
        if (server_id, subject) not in self.__dict__.get("user_tokens", {}):
            raise AppError("mcp_user_auth_required", 409, "x")
        return await self.list_tools(server_name)


class FakeJobResults:
    """`JobResults` yerine: bekleme anında kuyruktaki açılış işini (DZ3 A3) iş akışının sırasıyla koşar —
    `workflows/provision.py` ile aynı adımlar. `pending` açıkken iş sürüyor sayılır (202, iş kuyrukta kalır)."""

    def __init__(self, world, provisioning) -> None:
        self._w, self._provisioning = world, provisioning       # provisioning: () -> ConnectionProvisioning
        self.pending = False

    async def wait(self, job_id, timeout_s):
        from modules.connections.contract import PROVISION_WORKFLOW
        if self.pending:
            return None
        (job,) = [j for j in self._w.jobs if j.job_id == job_id]
        self._w.jobs.remove(job)
        assert job.workflow == PROVISION_WORKFLOW and job.partition == job.args[0]
        return await run_provision(self._provisioning(), *job.args)


async def run_provision(svc, tenant_id, connection_id):
    """`workflows/provision.py`'nin adımları, DBOS'suz (yeniden deneme yok)."""
    from uuid import UUID

    from modules.connections.services.provisioning import PROVISIONED
    tenant, connection = UUID(str(tenant_id)), UUID(str(connection_id))
    try:
        await svc.create_servers(tenant, connection)
        await svc.check(tenant, connection)
    except AppError as exc:
        await svc.fail(tenant, connection, exc.code)
        return exc.code
    return PROVISIONED


class FakeResolver:
    def __init__(self) -> None:
        self.answers: dict[str, list[str]] = {}

    async def resolve(self, host):
        return self.answers.get(host, ["93.184.216.34"])


class FakeEmbedSessionStore:
    def __init__(self) -> None:
        self.sessions: dict[str, tuple] = {}

    async def put(self, digest, session, ttl_s):
        self.sessions[digest] = (session, ttl_s)

    async def get(self, digest):
        hit = self.sessions.get(digest)
        return hit[0] if hit else None


class FakeGuardrailGateway:
    """LiteLLM içerik filtresi yerine: hangi kiracıya hangi parametre uygulandı."""

    def __init__(self) -> None:
        self.applied: dict = {}                     # tenant_id → (takım adı, {ek: parametreler | None})
        self.loaded: dict = {}                      # tenant_id → bellekte yüklü ekler (KR)
        self.down = False
        self.full = False                           # geçidin geri çağrı sınırı dolu: yeni koruyucu yüklenmez
        self.removed: list = []

    async def apply(self, tenant_id, team_alias, guardrails):
        from hisar_core.errors import AppError
        if self.down:
            raise AppError("guardrail_unavailable", 502, "x")
        self.applied[tenant_id] = (team_alias, guardrails)
        wanted = {k for k, v in guardrails.items() if v is not None}
        self.loaded[tenant_id] = set() if self.full else wanted
        if wanted - self.loaded[tenant_id]:
            raise AppError("guardrail_not_loaded", 502, "x")

    async def tenants(self):
        return {t for t, (_, g) in self.applied.items() if any(v is not None for v in g.values())}

    async def missing(self, tenant_id, suffixes):
        return [s for s in suffixes if s not in self.loaded.get(tenant_id, set())]

    async def remove(self, tenant_id):
        self.applied.pop(tenant_id, None)
        self.loaded.pop(tenant_id, None)
        self.removed.append(tenant_id)


def _tree(g: str, path: str) -> bool:
    return g == path or g.startswith(f"{path}/")


class _FakeGroupRefs:
    """GroupReferences (YT3 K6): kayıtların kullanır listesinde grup yolu ve alt yolları; sayar, temizler."""

    kind = ""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def count(self, path):
        return sum(any(_tree(g, path) for g in r.allowed_groups) for r in self._records().values())

    async def sole_use(self, path):
        return sum(bool(r.allowed_groups) and all(_tree(g, path) for g in r.allowed_groups)
                   for r in self._records().values())

    async def remove(self, path):
        changed = {k: replace(r, allowed_groups=tuple(g for g in r.allowed_groups if not _tree(g, path)))
                   for k, r in self._records().items() if any(_tree(g, path) for g in r.allowed_groups)}
        self._store(changed)
        return len(changed)

    async def granted(self, groups):
        from hisar_core.resource_access import GrantedRecord, Grants
        out = []
        for k, r in self._records().items():
            grants = Grants(*(tuple(getattr(r, c, ())) for c in
                              ("allowed_groups", "view_groups", "edit_groups", "delete_groups")))
            if set(groups) & {*grants.allowed, *grants.view, *grants.edit, *grants.delete}:
                out.append(GrantedRecord(self.kind, str(k), getattr(r, "name", str(k)), grants))
        return out


class _FakeAssistantGroupRefs(_FakeGroupRefs):
    kind = "assistant"

    def _records(self):
        return {i: a for i, (t, a) in self._w.assistants.items() if t == self._t}

    def _store(self, changed):
        self._w.assistants.update({i: (self._t, a) for i, a in changed.items()})


class _FakeCollectionGroupRefs(_FakeGroupRefs):
    kind = "collection"

    def _records(self):
        return {i: c for i, c in self._w.collections.items() if c.tenant_id == self._t}

    def _store(self, changed):
        self._w.collections.update(changed)


class _FakeConnectionGroupRefs(_FakeGroupRefs):
    kind = "connection"

    def _records(self):
        return {i: c for i, (t, c) in self._w.mcp.items() if t == self._t}

    def _store(self, changed):
        self._w.mcp.update({i: (self._t, c) for i, c in changed.items()})


class _FakeVoiceAccess:
    """VoiceAccess (YT3 K9): testin koyduğu gruba kısıtlı sesler (`world.voice_groups`: kimlik → gruplar)."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def groups(self):
        return dict(self._w.__dict__.get("voice_groups", {}).get(self._t, {}))


class _FakeAssistants:
    """AssistantRepository: kiracı süzgeci RLS gibi; koleksiyon bağı yalnızca aynı kiracı (bileşik FK gibi)."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self):
        return {i: a for i, (t, a) in self._w.assistants.items() if t == self._t}

    async def list(self):
        return sorted(self._mine().values(), key=lambda a: a.created_at)

    async def get(self, assistant_id):
        return self._mine().get(assistant_id)

    async def count(self):
        return len(self._mine())

    async def slugs(self):
        return {a.slug for a in self._mine().values()}

    async def slugs_like(self, base):
        return {a.slug for a in self._mine().values() if a.slug == base or a.slug.startswith(base + "-")}

    async def create(self, slug, name, description, template_slug, template_version, definition, created_by):
        from modules.studio.contract import Assistant

        aid = uuid4()
        self._w.assistants[aid] = (self._t, Assistant(aid, slug, name, description, template_slug, template_version,
                                                      definition, (), _now(), _now()))
        return aid

    async def update(self, assistant_id, name, description, definition):
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, name=name, description=description, definition=definition,
                                                       updated_at=_now()))

    async def apply_template(self, assistant_id, version, definition):
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, definition=definition, template_version=version,
                                                       updated_at=_now()))

    async def dismiss_template(self, assistant_id, version):
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, template_dismissed_version=version))

    async def set_collections(self, assistant_id, collection_ids):
        for cid in collection_ids:
            c = self._w.collections.get(cid)
            assert c is not None and c.tenant_id == self._t, "bileşik FK ihlali"
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, collection_ids=tuple(collection_ids)))

    async def delete(self, assistant_id):
        self._w.assistants.pop(assistant_id, None)
        getattr(self._w, "avatars", {}).pop(assistant_id, None)

    async def set_access(self, assistant_id, grants):
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, allowed_groups=grants.allowed, view_groups=grants.view,
                                                       edit_groups=grants.edit, delete_groups=grants.delete))

    async def set_archived(self, assistant_id, by):
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, archived_at=_now() if by else None))

    async def delegated_by(self, slug):
        return sorted(a.name for a in self._mine().values()
                      if a.archived_at is None and a.slug != slug
                      and any(d.assistant == slug for d in a.definition.delegates))

    async def value_minutes(self):
        return dict(self._w.__dict__.setdefault("value_minutes", {}))

    async def set_value_minutes(self, assistant_id, minutes):
        self._w.__dict__.setdefault("value_minutes", {})[assistant_id] = minutes

    async def set_avatar(self, assistant_id, avatar):
        images = self._w.__dict__.setdefault("avatars", {})
        if avatar != "upload":
            images.pop(assistant_id, None)
        value = f"upload:{images[assistant_id][1][:12]}" if avatar == "upload" else avatar
        t, a = self._w.assistants[assistant_id]
        self._w.assistants[assistant_id] = (t, replace(a, avatar=value))

    async def save_avatar_image(self, assistant_id, image, sha256):
        self._w.__dict__.setdefault("avatars", {})[assistant_id] = (image, sha256)

    async def avatar_image(self, assistant_id):
        return self._w.__dict__.get("avatars", {}).get(assistant_id) if assistant_id in self._mine() else None

    # --- sürümler (ADR-043): değişmez, yalnızca eklenir ---
    def _versions(self, assistant_id):
        return self._w.__dict__.setdefault("assistant_versions", {}).setdefault(assistant_id, [])

    async def add_version(self, assistant_id, definition, collection_ids, skills_snapshot, fingerprint, note, actor,
                          target="all"):
        from modules.studio.contract import AssistantVersion
        versions = self._versions(assistant_id)
        v = AssistantVersion(len(versions) + 1, definition, tuple(collection_ids), fingerprint, note, actor, _now(),
                             dict(skills_snapshot))
        versions.append(v)
        self._w.__dict__.setdefault("skill_snapshots", {})[(assistant_id, v.version)] = dict(skills_snapshot)
        await self.point(assistant_id, v.version, test=True, production=target == "all")
        return v.version

    async def point(self, assistant_id, version, *, test, production):
        t, a = self._w.assistants[assistant_id]
        v = next(x for x in self._versions(assistant_id) if x.version == version)
        if production:
            a = replace(a, published_version=version, published_fingerprint=v.fingerprint, published_at=v.published_at,
                        published_voice=v.definition.voice is not None, published_code_exec=v.definition.code_exec)
        if test:
            a = replace(a, test_version=version)
        self._w.assistants[assistant_id] = (t, a)

    async def versions(self, assistant_id):
        return list(reversed(self._versions(assistant_id))) if assistant_id in self._mine() else []

    async def version(self, assistant_id, version):
        if assistant_id not in self._mine():
            return None
        return next((v for v in self._versions(assistant_id) if v.version == version), None)


class _FakeUsers:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def get_by_subject(self, subject: str) -> User | None:
        return self._w.users.get(self._t, {}).get(subject)   # yalnızca kendi kiracısı (RLS gibi)

    def _mine(self) -> dict[str, User]:
        return self._w.users.setdefault(self._t, {})

    async def get(self, user_id: UUID) -> User | None:
        return next((u for u in self._mine().values() if u.id == user_id), None)

    async def list(self) -> list[User]:
        return list(self._mine().values())

    async def create(self, subject: str, email: str, role: Role, groups=()) -> User:
        if any(subject in us or any(u.email == email.lower() for u in us.values())
               for tid, us in self._w.users.items() if tid != self._t):
            raise AppError("user_in_other_tenant", 409, "x")     # tenant_members PK / e-posta tekil (0099)
        if subject in self._mine() or any(u.email == email for u in self._mine().values()):
            raise AppError("user_exists", 409, "x")
        u = User(uuid4(), self._t, subject, email, role, tuple(groups))
        self._mine()[subject] = u
        return u

    async def update(self, user_id: UUID, role: Role, groups) -> User:
        u = await self.get(user_id)
        self._mine()[u.subject] = replace(u, role=role, groups=tuple(groups))
        return self._mine()[u.subject]

    async def delete(self, user_id: UUID) -> None:
        u = await self.get(user_id)
        if u:
            del self._mine()[u.subject]

    async def set_subject(self, user_id: UUID, subject: str) -> None:
        u = await self.get(user_id)
        if u:
            del self._mine()[u.subject]
            self._mine()[subject] = replace(u, subject=subject)

    async def with_role(self, role: Role) -> list[User]:
        return [u for u in self._mine().values() if u.role is role]

    async def with_permission(self, permission) -> list[User]:
        return [u for u in self._mine().values() if u.can(permission)]

    async def set_permissions(self, user_id: UUID, permissions) -> None:
        u = await self.get(user_id)
        self._mine()[u.subject] = replace(u, permissions=frozenset(permissions))

    async def lock_owners(self) -> int:
        return len(await self.with_role(Role.OWNER))

    async def touch_login(self, subject: str, email: str, permissions, groups=None) -> User | None:
        u = self._mine().get(subject)
        if u is None:
            return None              # ADR-015: satır oluşturmaz
        self._mine()[subject] = replace(u, email=email, permissions=frozenset(permissions),
                                        groups=tuple(sorted(groups)) if groups is not None else u.groups)
        return self._mine()[subject]


class _FakeTenants:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def get(self) -> Tenant | None:
        return self._w.tenants.get(self._t)

    async def create(self, name: str, slug: str, requested_by: str, requester_email: str | None = None) -> Tenant:
        if any(t.slug == slug for t in self._w.tenants.values()):
            raise AppError("slug_taken", 409, "x")
        if any(sub == requested_by and self._w.tenants[tid].status in
               (TenantStatus.PENDING_APPROVAL, TenantStatus.PROVISIONING)
               for tid, sub in self._w.requested_by.items()):
            raise AppError("signup_pending", 409, "x")     # kısmi benzersiz indeksin karşılığı
        t = Tenant(self._t, name, slug, TenantStatus.PENDING_APPROVAL)
        self._w.tenants[self._t] = t
        self._w.users.setdefault(self._t, {})
        self._w.requested_by[self._t] = requested_by
        return t

    async def transition(self, allowed_from, to) -> bool:
        t = self._w.tenants.get(self._t)
        if t is None or t.status not in allowed_from:
            return False
        self._w.tenants[self._t] = replace(t, status=to)
        return True

    async def release_slug(self) -> None:
        t = self._w.tenants[self._t]
        self._w.tenants[self._t] = replace(t, slug=f"{t.slug}~reddedildi~{str(t.id)[:8]}")

    async def set_litellm_team(self, team_id: str) -> None:
        self._w.team_ids[self._t] = team_id

    async def litellm_team(self) -> str | None:
        return self._w.team_ids.get(self._t)

    # kurumun saat dilimi (DZ3 A5): boşsa kurulum varsayılanı
    async def timezone(self) -> str:
        from hisar_core.config import get_settings
        return self._w.__dict__.get("timezones", {}).get(self._t) or get_settings().default_timezone

    async def set_timezone(self, name: str | None) -> None:
        self._w.__dict__.setdefault("timezones", {})[self._t] = name


class _FakeIdempotency:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def reserve(self, scope: str, key: str, request_hash: str) -> dict | None:
        found = self._w.idempotency.get((self._t, scope, key))
        if found is None:
            self._w.idempotency[(self._t, scope, key)] = (request_hash, None)
            return None
        if found[0] != request_hash:
            raise AppError("idempotency_key_reused", 422, "x")
        if found[1] is None:
            raise AppError("idempotency_in_progress", 409, "x")
        return found[1]

    async def complete(self, scope: str, key: str, response: dict) -> None:
        h, _ = self._w.idempotency[(self._t, scope, key)]
        self._w.idempotency[(self._t, scope, key)] = (h, response)

    async def release(self, scope: str, key: str) -> None:
        if self._w.idempotency.get((self._t, scope, key), ("", {}))[1] is None:
            self._w.idempotency.pop((self._t, scope, key), None)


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
        from datetime import UTC, datetime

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
        from dataclasses import replace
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


class _FakeRuns:
    """Asistan koşu özetleri (ADR-031): SQL toplamı DB testinde; burada kuruma göre hazır satırlar."""

    def __init__(self, world, tenant_id) -> None:
        self._rows = getattr(world, "run_stats", {}).get(tenant_id, {})
        self.ranges: list = []

    async def per_assistant(self, start, end, slug=None):
        self.ranges.append((start, end))
        return [r for r in self._rows.get("per_assistant", []) if slug is None or r["assistant_slug"] == slug]

    async def daily(self, start, end, slug=None):
        return [r for r in self._rows.get("daily", []) if slug is None or r["assistant_slug"] == slug]

    async def activity(self, start, end, timezone, slug=None):
        return self._rows.get("activity", [])

    async def channels_daily(self, start, end, slug=None):
        return self._rows.get("channels", [])

    async def errors_by_category(self, start, end, slug=None):
        return [r for r in self._rows.get("categories", []) if slug is None or r["assistant_slug"] == slug]

    async def guard_blocks(self, start, end, slug=None):
        return self._rows.get("guards", [])

    async def reliability(self, start, end, slug=None):
        return self._rows.get("reliability", [])

    async def connections(self, start, end, slug=None):
        return self._rows.get("connections", [])

    async def recent_errors(self, start, end, limit, slug=None):
        return [r for r in self._rows.get("recent", []) if slug is None or r["assistant_slug"] == slug][:limit]

    async def list_runs(self, start, end, slug, channel, finish, limit, before=None):
        rows = [r for r in self._rows.get("runs", []) if (slug is None or r["assistant_slug"] == slug)
                and (channel is None or r["channel"] == channel) and (finish is None or r["finish"] == finish)
                and (before is None or r["started_at"] < before)]
        return sorted(rows, key=lambda r: r["started_at"], reverse=True)[:limit]

    async def get_run(self, run_id):
        return next((r for r in self._rows.get("runs", []) if r["id"] == run_id), None)

    async def end_users(self, start, end, limit):
        return self._rows.get("end_users", [])[:limit]

    async def users(self, start, end, limit):
        return self._rows.get("users", [])[:limit]

    async def value(self, start, end):
        return self._rows.get("value", [])

    async def tokens_since(self, since, subject=None):
        return {k: v for k, v in self._rows.get("month_tokens", {}).items() if subject is None or k == subject}


class _FakeBilling:
    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    async def get(self):
        from modules.platform.domain.billing import Billing
        return getattr(self._w, "billing", {}).get(self._t, Billing())


class _FakeLimitStore:
    """LimitStore: kuruma özel değerler + gerçek depo gibi `limit.changed` denetim kaydı."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self) -> dict:
        overrides = getattr(self._w, "limit_overrides", None)
        if overrides is None:
            self._w.limit_overrides = overrides = {}
        return overrides.setdefault(self._t, {})

    async def overrides(self, tenant_id):
        return dict(self._mine())

    async def save(self, tenant_id, limit, old, new, actor, reason):
        self._mine()[limit] = new
        self._w.audit.append((self._t, "limit.changed", limit.value, {"old": old, "new": new, "by": actor,
                                                                      "reason": reason}))

    async def remove(self, tenant_id, limit, old, new, actor, reason):
        self._mine().pop(limit, None)
        self._w.audit.append((self._t, "limit.changed", limit.value, {"old": old, "new": new, "by": actor,
                                                                      "reason": reason, "reset": True}))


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
            "created_at": old["created_at"] if old else _now()}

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


class _FakeSso:
    """SsoRepository (ADR-034): kurum başına tek satır; alan adı kurumlar arası tekil."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    def _put(self, **changes) -> None:
        cfg, secret = self._w.sso[self._t]
        secret = changes.pop("secret", secret)
        self._w.sso[self._t] = (replace(cfg, updated_at=_now(), **changes), secret)

    async def get(self, *, lock=False):
        row = self._w.sso.get(self._t)
        return row[0] if row else None

    async def save_draft(self, d):
        from modules.platform.domain.sso import Protocol, SsoConfig, SsoStatus, new_domain_token
        if any(c.domain == d.domain for t, (c, _) in self._w.sso.items() if t != self._t):
            raise AppError("sso_domain_taken", 409, "x")
        current = self._w.sso.get(self._t)
        cfg, secret = current if current else (None, None)
        same = cfg is not None and cfg.domain == d.domain
        secret = None if d.protocol is Protocol.SAML else (d.client_secret or secret)
        new = SsoConfig(d.protocol, d.provider, d.metadata_url, d.client_id, secret is not None, d.domain,
                        cfg.domain_token if same else new_domain_token(), cfg.domain_verified_at if same else None,
                        d.email_claim, d.group_claim, SsoStatus.DRAFT,
                        cfg.live if cfg else False, cfg.enabled if cfg else True, updated_at=_now())
        self._w.sso[self._t] = (new, secret)
        return new

    async def mark_verified(self):
        self._put(domain_verified_at=_now())

    async def submit(self, actor):
        from modules.platform.domain.sso import SsoStatus
        self._put(status=SsoStatus.SUBMITTED, submitted_by=actor, submitted_at=_now(), review_note=None)

    async def review(self, approved, actor, note):
        from modules.platform.domain.sso import SsoStatus
        cfg, _ = self._w.sso[self._t]
        self._put(status=SsoStatus.APPROVED if approved else SsoStatus.REJECTED, reviewed_by=actor,
                  reviewed_at=_now(), review_note=note, has_secret=False, secret=None, live=cfg.live or approved)

    async def unlink(self, actor, note):
        from modules.platform.domain.sso import SsoStatus
        self._put(live=False, status=SsoStatus.DRAFT, has_secret=False, secret=None, reviewed_by=actor,
                  review_note=note)

    async def secret(self):
        row = self._w.sso.get(self._t)
        return row[1] if row else None

    async def legacy_group_map(self):
        return dict(self._w.sso_legacy_group_map.get(self._t, {}))

    async def clear_legacy_group_map(self):
        self._w.sso_legacy_group_map.pop(self._t, None)

    async def set_enabled(self, enabled):
        self._put(enabled=enabled)

    async def delete(self):
        self._w.sso.pop(self._t, None)


class FakeTxt:
    def __init__(self) -> None:
        self.records: dict[str, list[str]] = {}

    async def txt(self, name):
        return self.records.get(name, [])


class FakeSsoIdentity:
    """SsoIdentityAdmin: Keycloak'a uygulananlar kaydedilir."""

    def __init__(self) -> None:
        self.idps: dict[str, tuple[str, dict, list, str]] = {}    # idp alias → (org, temsil, eşleyiciler, alan)
        self.imported: list[tuple[str, str]] = []
        self.fail_import = False

    async def import_idp_config(self, slug, protocol, metadata_url):
        if self.fail_import:
            raise AppError("sso_metadata_unreadable", 422, "x")
        self.imported.append((protocol, metadata_url))
        return {"issuer": "https://login.example.com/x"} if protocol == "oidc" else {"entityId": "urn:x"}

    async def ensure_idp(self, slug, representation, mappers):
        self.idps[representation["alias"]] = (slug, representation, mappers)

    async def remove_idp(self, slug, idp_alias):
        self.idps.pop(idp_alias, None)

    async def migrate_group_map(self, slug, link, legacy):
        self.migrated = getattr(self, "migrated", []) + [(slug, link, dict(legacy))]
        return [f"SSO grup eşlemesi taşındı: {len(legacy)} değer"] if legacy else []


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
        self._w.question_settings[self._t] = (enabled, salt, actor, _now())
        if not enabled:
            self._w.captured_questions[:] = [q for q in self._w.captured_questions if q[0] != self._t]
            self._w.question_topics.pop(self._t, None)

    async def capture(self, assistant_slug, person, question, not_found):
        self._w.captured_questions.append((self._t, assistant_slug, person, question, not_found))

    async def topics(self, assistant_slug):
        rows = self._w.question_topics.get(self._t, {}).get(assistant_slug, [])
        return rows, (_now() if rows else None)

    async def all_topics(self, limit=30):
        rows = [{"assistant_slug": slug, **r} for slug, items in self._w.question_topics.get(self._t, {}).items()
                for r in items]
        return sorted(rows, key=lambda r: -r["questions"])[:limit]


class _FakeLimitHistory:
    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    async def recent(self, limit):
        rows = [{"key": r, "detail": d, "created_at": _now()} for t, a, r, d in self._w.audit
                if t == self._t and a == "limit.changed"]
        return list(reversed(rows))[:limit]


class _FakeAudit:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def append(self, action, resource=None, detail=None, actor_type="system", user_id=None) -> None:
        assert actor_type in ("user", "assistant", "system"), f"audit_log CHECK (göç 0001): {actor_type}"
        self._w.audit.append((self._t, action, resource, detail or {}))
        self._w.audit_users[len(self._w.audit) - 1] = user_id

    async def history(self, actions, *, user=None, names=(), since=None, before=None, limit=50):
        from modules.platform.domain.access_history import AuditRow
        out = []
        for i in range(len(self._w.audit) - 1, -1, -1):
            t, action, resource, detail = self._w.audit[i]
            row_id = i + 1
            if t != self._t or action not in actions or (before is not None and row_id >= before):
                continue
            if user is not None and str(user) not in (resource, detail.get("user")):
                continue
            if names and resource not in names and detail.get("via") not in names:
                continue
            out.append(AuditRow(row_id, _now(), action, self._w.audit_users.get(i), resource, detail))
            if len(out) >= limit:
                break
        return out

    async def recent(self, limit, exclude_prefixes=()):
        mine = [a for t, a, _, _ in self._w.audit if t == self._t and not a.startswith(tuple(exclude_prefixes))]
        return [(a, _now()) for a in reversed(mine)][:limit]


class FakeTenantRealms:
    """TenantRealms (YT1): realm başına e-posta → kimlik; e-posta gönderimleri sayılır; `fail_after_user` ilk
    e-postada keser."""
    def __init__(self, fail_after_user=False):
        self.realms, self.users, self.emails, self.fail = {}, {}, [], fail_after_user
        self.roles: dict[str, dict] = {}            # slug → ad → TenantRole (hazır roller, RS)
        self.markers: dict[str, dict] = {}          # slug → realm öznitelikleri

    async def list_roles(self, slug):
        return list(self.roles.setdefault(slug, {}).values())

    async def create_role(self, slug, role):
        self.roles.setdefault(slug, {})[role.name] = role

    async def realm_attribute(self, slug, key):
        return self.markers.get(slug, {}).get(key)

    async def set_realm_attribute(self, slug, key, value):
        self.markers.setdefault(slug, {})[key] = value

    async def ensure(self, slug, tenant_id, display_name):
        self.realms[slug] = tenant_id
        return []

    async def ensure_user(self, slug, email, roles):
        key = (slug, email)
        self.users.setdefault(key, (f"t-{slug}-{len(self.users)}", roles))
        return self.users[key][0], True             # parola henüz belirlenmedi

    async def send_setup_email(self, slug, subject):
        if self.fail:
            self.fail = False
            raise AppError("identity_unavailable", 502, "Kimlik sağlayıcıya ulaşılamıyor")
        self.emails.append((slug, subject))


class FakeTeams:
    def __init__(self) -> None:
        self.teams: dict[UUID, str] = {}
        self.create_calls = 0
        self.fail_next = False
        self.suspended: set[str] = set()

    budgets: dict = {}

    rates: dict = {}

    async def set_team_rate(self, team_id: str, tpm: int, rpm: int):
        self.rates = {**self.rates, team_id: (tpm, rpm)}

    async def set_team_budget(self, team_id: str, max_budget):
        self.budgets = {**self.budgets, team_id: max_budget}

    async def suspend_team(self, team_id: str) -> int:
        self.suspended.add(team_id)
        return 2

    async def reactivate_team(self, team_id: str) -> int:
        self.suspended.discard(team_id)
        return 2

    async def ensure_team(self, tenant_id: UUID, slug: str) -> str:
        if self.fail_next:
            self.fail_next = False
            raise AppError("gateway_unavailable", 502, "x")
        if tenant_id not in self.teams:
            self.create_calls += 1
            self.teams[tenant_id] = f"team-{slug}"
        return self.teams[tenant_id]


class FakeNotifier:
    def __init__(self, broken: bool = False) -> None:
        self.sent: list[tuple[str, str]] = []
        self.signups: list[tuple[str, str, str, str]] = []
        self.broken = broken

    async def change_requested(self, to, tenant_name, kind_label, target_label, requester):
        self.__dict__.setdefault("changes", []).append(("requested", to, kind_label, target_label))

    async def change_decided(self, to, tenant_name, kind_label, target_label, approved, note):
        self.__dict__.setdefault("changes", []).append(("approved" if approved else "rejected", to, kind_label,
                                                        target_label))

    async def restore_notice(self, to, tenant_name, assistant_name, version):
        self.__dict__.setdefault("changes", []).append(("restore", to, assistant_name, version))

    async def task_notice(self, to, tenant_name, task_id, kind):
        self.__dict__.setdefault("tasks", []).append((to, task_id, kind))

    async def task_digest(self, to, tenant_name, writes, failed, lowered):
        self.__dict__.setdefault("digests", []).append((to, writes, failed, lowered))

    async def task_result(self, to, tenant_name, task_id, task_name, text, truncated):
        self.__dict__.setdefault("results", []).append((to, task_id, text, truncated))

    async def signup_received(self, to: str, tenant_name: str, slug: str, requester_domain: str) -> None:
        if self.broken:
            raise OSError("SMTP yok")
        self.signups.append((to, tenant_name, slug, requester_domain))

    async def tenant_approved(self, email: str, tenant_name: str) -> None:
        if self.broken:
            raise OSError("SMTP yok")
        self.sent.append((email, tenant_name))


class FakeLock:
    def __init__(self) -> None:
        self.held = False

    @asynccontextmanager
    async def __call__(self):
        if self.held:
            raise AppError("provisioning_in_progress", 409, "x")
        self.held = True
        try:
            yield
        finally:
            self.held = False


def claims(subject: str, verified: bool = True, sid: str | None = None) -> IdentityClaims:
    return IdentityClaims(subject, f"{subject}@test", verified,
                          idp_session_id=sid or f"sid-{subject}", id_token=f"idtok-{subject}")


class FakeIdentityUsers:
    """RealmAdmin (YT1, YT2): kurum realm'i başına hesaplar; rol, çıkış, silme ve kurulum e-postası kaydedilir; kurum
    rolleri, gruplar, üyelik ve gruba rol Keycloak gibi (etkin izinler doğrudan + grup + sistem rolü)."""

    def __init__(self) -> None:
        self.accounts: dict[tuple[str, str], str] = {}      # (kısa ad, e-posta) → sub
        self.with_password: set[str] = set()
        self.roles: dict[str, str] = {}                      # sub → sistem rolü
        self.extra_permissions: dict[str, frozenset[str]] = {}   # sub → kurum rolünden gelen izinler (YT2)
        self.logouts: list[str] = []
        self.removed: list[str] = []
        self.emails_sent: list[str] = []
        self.custom_roles: dict[tuple[str, str], TenantRole] = {}    # (kısa ad, rol adı) → rol
        self.grants: dict[tuple[str, str], set[str]] = {}            # (kısa ad, sub) → kurum rolleri
        self.group_roles: dict[tuple[str, str], set[str]] = {}       # (kısa ad, grup) → gruba verilen roller
        self.members: dict[tuple[str, str], set[str]] = {}           # (kısa ad, grup) → üyeler
        self.sso_links: dict[str, object] = {}                       # kısa ad → SsoLink (Keycloak'taki sağlayıcı)
        self.sso_values: dict[tuple[str, str], tuple[str, ...]] = {}  # (kısa ad, grup) → SSO değerleri (YT2 K7)

    def existing(self, slug: str, email: str) -> str:
        """Kurum realm'inde parolasını belirlemiş hesap."""
        sub = self.accounts.setdefault((slug, email), f"kc-{slug}-{email.split('@')[0]}")
        self.with_password.add(sub)
        return sub

    async def ensure_user(self, slug: str, email: str, roles=(), verified: bool = True) -> tuple[str, bool]:
        sub = self.accounts.setdefault((slug, email), f"kc-{slug}-{email.split('@')[0]}")
        return sub, sub not in self.with_password

    async def set_role(self, slug: str, subject: str, role: str) -> bool:
        changed = self.roles.get(subject) != role
        self.roles[subject] = role
        if changed:
            self.logouts.append(subject)
        return changed

    def _role_perms(self, slug: str, name: str) -> frozenset[str]:
        from hisar_core.permissions import CATALOG
        if name.startswith("rol:k-"):
            return self.custom_roles[(slug, name)].permissions if (slug, name) in self.custom_roles else frozenset()
        system = name.removeprefix("rol:")
        return frozenset(p.value for p, info in CATALOG.items() if system in info.roles)

    async def effective_permissions(self, slug: str, subject: str) -> frozenset[str]:
        from hisar_core.permissions import permissions_for_role
        out = self.extra_permissions.get(subject, frozenset()) | permissions_for_role(self.roles.get(subject))
        for role in self.grants.get((slug, subject), set()):
            out |= self._role_perms(slug, role)
        for group in await self.user_groups(slug, subject):
            out |= await self.group_permissions(slug, group)
        return out

    async def send_setup_email(self, slug: str, subject: str) -> None:
        self.emails_sent.append(subject)

    async def remove(self, slug: str, subject: str) -> None:
        self.removed.append(subject)

    # --- YT2: kurum rolleri ---
    async def list_roles(self, slug):
        system = [TenantRole(f"rol:{r}", "", "Sistem rolü", self._role_perms(slug, f"rol:{r}"))
                  for r in ("owner", "admin", "member")]
        return system + sorted((r for (s, _), r in self.custom_roles.items() if s == slug), key=lambda r: r.name)

    async def role(self, slug, name):
        if name.startswith("rol:k-"):
            return self.custom_roles.get((slug, name))
        return next((r for r in await self.list_roles(slug) if r.name == name), None)

    async def create_role(self, slug, role):
        if (slug, role.name) in self.custom_roles:
            raise AppError("role_exists", 409, "x")
        self.custom_roles[(slug, role.name)] = role

    async def update_role(self, slug, role):
        self.custom_roles[(slug, role.name)] = role

    async def delete_role(self, slug, name):
        self.custom_roles.pop((slug, name), None)
        for (s, _), held in [*self.grants.items(), *self.group_roles.items()]:
            if s == slug:
                held.discard(name)

    async def role_holders(self, slug, name):
        users = sorted(sub for (s, sub), held in self.grants.items() if s == slug and name in held)
        groups = sorted(g for (s, g), held in self.group_roles.items() if s == slug and name in held)
        return users, groups

    async def grant_role(self, slug, subject, name):
        self.grants.setdefault((slug, subject), set()).add(name)

    async def revoke_role(self, slug, subject, name):
        self.grants.get((slug, subject), set()).discard(name)

    async def access_sources(self, slug, subject):
        direct = sorted(self.grants.get((slug, subject), set()) | (
            {f"rol:{self.roles[subject]}"} if subject in self.roles else set()))
        groups = tuple(TenantGroup(g, tuple(sorted(self.group_roles[(slug, g)])))
                       for g in await self.user_groups(slug, subject))
        named = {*direct, *(r for g in groups for r in g.roles)}
        effective = frozenset(named) | await self.effective_permissions(slug, subject)
        return AccessSources(tuple(direct), groups, effective, {n: self._role_perms(slug, n) for n in named})

    # --- YT2: gruplar ---
    async def list_groups(self, slug):
        """Ağacın bütün grupları (yol); alt grup Keycloak'taki gibi üst grubun rollerini ayrıca taşımaz."""
        return [TenantGroup(g, tuple(sorted(r))) for (s, g), r in sorted(self.group_roles.items()) if s == slug]

    async def group(self, slug, name):
        return TenantGroup(name, tuple(sorted(self.group_roles[(slug, name)]))) if (slug, name) in self.group_roles else None

    def _require_group(self, slug, name):
        if (slug, name) not in self.group_roles:
            raise AppError("group_not_found", 404, "x")

    async def create_group(self, slug, name):
        if (slug, name) in self.group_roles:
            raise AppError("group_exists", 409, "x")
        parent = name.rpartition("/")[0]
        if parent and (slug, parent) not in self.group_roles:
            raise AppError("group_not_found", 404, "x")
        self.group_roles[(slug, name)] = set()

    async def delete_group(self, slug, name):
        """Alt gruplarıyla birlikte (Keycloak)."""
        for s, g in [k for k in self.group_roles if k[0] == slug and (k[1] == name or k[1].startswith(f"{name}/"))]:
            self.group_roles.pop((s, g), None)
            self.members.pop((s, g), None)

    async def group_members(self, slug, name):
        self._require_group(slug, name)
        return sorted(self.members.get((slug, name), set()))

    async def add_member(self, slug, name, subject):
        self._require_group(slug, name)
        self.members.setdefault((slug, name), set()).add(subject)

    async def remove_member(self, slug, name, subject):
        self._require_group(slug, name)
        self.members.get((slug, name), set()).discard(subject)

    async def user_groups(self, slug, subject):
        return tuple(sorted(g for (s, g), m in self.members.items() if s == slug and subject in m))

    async def set_group_roles(self, slug, name, roles):
        self._require_group(slug, name)
        self.group_roles[(slug, name)] = set(roles)

    async def group_permissions(self, slug, name):
        """Üst grupların rolleri de (Keycloak'ın grup bileşik eşlemesi gibi)."""
        self._require_group(slug, name)
        out: frozenset[str] = frozenset()
        parts = name.split("/")
        for path in ("/".join(parts[:i]) for i in range(1, len(parts) + 1)):
            for role in self.group_roles.get((slug, path), ()):
                out |= self._role_perms(slug, role)
        return out

    # --- YT2 K7: SSO grup eşlemesi ---
    async def sso_link(self, slug):
        return self.sso_links.get(slug)

    async def group_sso_rules(self, slug, name):
        return self.sso_values.get((slug, name), ())

    async def set_group_sso_rules(self, slug, name, link, rules):
        """YT3 K5: kural listesi (kural = koşullar VE); saklanan tam olarak budur."""
        if rules and (slug not in self.sso_links or link is None):
            raise AppError("sso_not_live", 409, "x")
        if rules:
            self.sso_values[(slug, name)] = tuple(rules)
        else:
            self.sso_values.pop((slug, name), None)

class FakeApiKeyGateway:
    """ApiKeyGateway: LiteLLM'in davranışını taklit eder (ad tüm sistemde benzersiz, özetle erişim)."""

    month_spend = 0.0

    async def team_spend(self, team_id: str) -> float:
        return self.month_spend

    def __init__(self) -> None:
        self.keys: dict[str, ApiKey] = {}
        self.aliases: set[str] = set()
        self.create_calls = 0
        self.fail_next = False
        self.chat_secrets: dict[str, tuple[str, tuple[str, ...], int]] = {}
        self.secrets: dict[str, tuple[str, str]] = {}          # ham müşteri anahtarı → (kimlik, tenant_id)
        self.embed_meta: dict[str, tuple[str, bool]] = {}      # gömme anahtarı → (asistan, kısıtlı)

    async def list_keys(self, team_id: str) -> list[ApiKey]:
        return [k for k in self.keys.values() if k.team_id == team_id]

    async def get_key(self, key_id: str) -> ApiKey | None:
        return self.keys.get(key_id)

    async def create_key(self, team_id, tenant_id, slug, name, max_budget, rpm_limit):
        if self.fail_next:
            self.fail_next = False
            raise AppError("gateway_unavailable", 502, "x")
        if f"{slug}/{name}" in self.aliases:
            raise AppError("key_name_taken", 409, "x")
        self.create_calls += 1
        self.aliases.add(f"{slug}/{name}")
        secret = "sk-" + secrets.token_urlsafe(12)
        key = ApiKey(secrets.token_hex(16), team_id, name, f"sk-...{secret[-4:]}", max_budget, rpm_limit,
                     0.0, False, datetime.now(UTC))
        self.keys[key.id] = key
        self.secrets[secret] = (key.id, str(tenant_id))
        self.__dict__.setdefault("alias_of", {})[key.id] = f"{slug}/{name}"
        return key, secret

    async def verify_secret(self, secret):
        from modules.platform.domain.api_key import VerifiedKey
        if secret in self.secrets:
            key_id, tenant = self.secrets[secret]
        elif secret in self.chat_secrets:
            key_id, tenant = self.chat_secrets[secret][0], None
        else:
            return None
        key = self.keys.get(key_id)
        if key is None:
            return None
        tenant = tenant or next((t for s2, (i, t) in self.secrets.items() if i == key_id), None) or "chat"
        return VerifiedKey(tenant, key.team_id, key.blocked, key.purpose)

    async def create_embed_key(self, team_id, tenant_id, slug, assistant_slug, groups, restricted, ttl_s):
        secret = "sk-embed-" + secrets.token_urlsafe(8)
        key = ApiKey(secrets.token_hex(16), team_id, f"gomme-{assistant_slug}", "sk-...embd", None, None,
                     0.0, False, datetime.now(UTC), purpose="embed")
        self.keys[key.id] = key
        self.chat_secrets[secret] = (key.id, tuple(groups), ttl_s)
        self.embed_meta[secret] = (assistant_slug, restricted)
        return key.id, secret

    async def create_chat_key(self, team_id, tenant_id, slug, groups, ttl_s, user=None, manager=False,
                              task_id=None, task_level=0, tpm_limit=0, max_budget=None, purpose="portal-chat"):
        self.__dict__.setdefault("key_budgets", []).append((tpm_limit, max_budget))
        secret = ("sk-task-" if task_id else "sk-chat-") + secrets.token_urlsafe(8)
        self.__dict__.setdefault("chat_managers", {})[secret] = manager
        if task_id:                                            # OT O1: görev anahtarı (kim, hangi görev)
            self.__dict__.setdefault("task_keys", {})[secret] = (user, tuple(groups), manager, task_id)
        key = ApiKey(secrets.token_hex(16), team_id, f"portal-sohbet-{len(self.keys)}", "sk-...chat", None, None,
                     0.0, False, datetime.now(UTC), purpose=purpose)
        self.keys[key.id] = key
        self.chat_secrets[secret] = (key.id, tuple(groups), ttl_s)
        return key.id, secret

    async def delete_key(self, key_id: str) -> None:
        """LiteLLM gibi: silinen anahtarın takma adı yeniden kullanılabilir (H19'da canlıda doğrulandı)."""
        self.keys.pop(key_id, None)
        self.aliases.discard(self.__dict__.get("alias_of", {}).pop(key_id, None))


def _now():
    return datetime.now(UTC)


class _FakeCollections:
    """Kiracı süzgeci RLS gibi: başka kiracının koleksiyonu yokmuş gibi davranır."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _with_counts(self, c: Collection) -> Collection:
        docs = [d for d in self._w.documents.values() if d.collection_id == c.id and d.deleted_at is None]
        return replace(c, document_count=len(docs), ready_count=sum(d.status is DocumentStatus.READY for d in docs),
                       failed_count=sum(d.status is DocumentStatus.FAILED for d in docs),
                       total_bytes=sum(d.size_bytes for d in docs))

    async def list(self):
        return [self._with_counts(c) for c in self._w.collections.values() if c.tenant_id == self._t]

    async def get(self, collection_id):
        c = self._w.collections.get(collection_id)
        return self._with_counts(c) if c and c.tenant_id == self._t else None

    async def count(self):
        return sum(c.tenant_id == self._t for c in self._w.collections.values())

    def _taken(self, name, except_id=None):
        return any(c.tenant_id == self._t and c.name == name and c.id != except_id for c in self._w.collections.values())

    async def create(self, name, description, groups, api_access=False, *, view=(), edit=(), delete=()):
        if self._taken(name):
            raise AppError("collection_name_taken", 409, "x")
        c = Collection(uuid4(), self._t, name, description, tuple(groups), _now(), _now(), api_access=api_access,
                       view_groups=tuple(view), edit_groups=tuple(edit), delete_groups=tuple(delete))
        self._w.collections[c.id] = c
        return c.id

    async def update(self, collection_id, name, description, groups, api_access=None, *, view=None, edit=None,
                     delete=None):
        if self._taken(name, collection_id):
            raise AppError("collection_name_taken", 409, "x")
        c = self._w.collections[collection_id]
        c = replace(
            c, name=name, description=description, allowed_groups=tuple(groups), updated_at=_now(),
            api_access=c.api_access if api_access is None else api_access,
            view_groups=c.view_groups if view is None else tuple(view),
            edit_groups=c.edit_groups if edit is None else tuple(edit),
            delete_groups=c.delete_groups if delete is None else tuple(delete))
        self._w.collections[collection_id] = c
        self._w.chunk_acl[collection_id] = acl_groups(c)

    async def set_archived(self, collection_id, actor):
        c = self._w.collections[collection_id]
        self._w.collections[collection_id] = replace(c, archived_at=_now() if actor else None, updated_at=_now())

    async def delete(self, collection_id):
        if (c := self._w.collections.get(collection_id)) and c.tenant_id == self._t:
            del self._w.collections[collection_id]
            for d in [d for d in self._w.documents.values() if d.collection_id == collection_id]:
                del self._w.documents[d.id]       # bileşik FK CASCADE


class _FakeDocuments:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self):
        return [d for d in self._w.documents.values() if d.tenant_id == self._t]

    async def list(self, collection_id):
        return [d for d in self._mine() if d.collection_id == collection_id and d.deleted_at is None]

    async def trash(self, collection_id):
        return sorted((d for d in self._mine() if d.collection_id == collection_id and d.deleted_at is not None),
                      key=lambda d: d.deleted_at, reverse=True)

    async def soft_delete(self, document_id, actor):
        d = await self.get(document_id)
        if d and d.deleted_at is None:
            self._w.documents[document_id] = replace(d, deleted_at=_now())

    async def restore(self, document_id):
        d = await self.get(document_id)
        if d and d.deleted_at is not None:
            self._w.documents[document_id] = replace(d, deleted_at=None)

    async def get(self, document_id):
        d = self._w.documents.get(document_id)
        return d if d and d.tenant_id == self._t else None

    async def get_by_filename(self, collection_id, filename, *, lock=False):
        return next((d for d in self._mine() if d.collection_id == collection_id and d.filename == filename), None)

    async def count_in_collection(self, collection_id):
        return len(await self.list(collection_id))

    async def create(self, document_id, collection_id, filename, mime_type, object_key, size_bytes, sha256, uploaded_by):
        if await self.get_by_filename(collection_id, filename):
            raise AppError("document_conflict", 409, "x")
        self._w.documents[document_id] = Document(document_id, self._t, collection_id, filename, mime_type,
                                                  object_key, size_bytes, sha256, 1, DocumentStatus.PENDING,
                                                  None, None, 0, _now(), _now())

    async def new_version(self, document_id, expected_version, mime_type, object_key, size_bytes, sha256, uploaded_by):
        d = await self.get(document_id)
        if d is None or d.version != expected_version:
            raise AppError("document_conflict", 409, "x")
        self._w.documents[document_id] = replace(d, version=d.version + 1, mime_type=mime_type, object_key=object_key,
                                                 size_bytes=size_bytes, sha256=sha256, status=DocumentStatus.PENDING,
                                                 error=None, updated_at=_now())

    async def delete(self, document_id):
        if await self.get(document_id):
            del self._w.documents[document_id]

    async def sections(self, document_id, groups, limit):
        d = await self.get(document_id)
        rows = self._w.document_sections.get(document_id, []) if d and d.deleted_at is None else []
        return [r for r, acl in rows if groups is None or not acl or set(acl) & set(groups)][:limit]


class FakeObjectStore:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.fail = False

    async def put(self, key, file, size, content_type):
        if self.fail:
            raise AppError("storage_unavailable", 502, "x")
        file.seek(0)
        self.objects[key] = file.read()

    async def delete_prefix(self, prefix):
        if self.fail:
            raise AppError("storage_unavailable", 502, "x")
        keys = [k for k in self.objects if k.startswith(prefix)]
        for k in keys:
            del self.objects[k]
        return len(keys)


class _FakeApiConnections:
    """ApiConnectionRepository: kiracıya süzülü; bağlantı silinince gider (FK CASCADE gibi)."""

    def __init__(self, world, tenant_id):
        self._w, self._t = world, tenant_id
        self._w.__dict__.setdefault("api_connections", {})

    def _mine(self, connection_id):
        row = self._w.api_connections.get(connection_id)
        return row if row and row["tenant"] == self._t and connection_id in self._w.mcp else None

    async def create(self, connection_id, auth, auth_name, secret_enc, source, title, version, operations):
        self._w.api_connections[connection_id] = {"tenant": self._t, "auth": auth, "auth_name": auth_name,
                                                  "secret_enc": secret_enc, "source": source, "title": title,
                                                  "version": version, "ops": list(operations)}

    async def get(self, connection_id):
        from modules.connections.adapters.pg_api_connections import ApiConnectionInfo
        row = self._mine(connection_id)
        return ApiConnectionInfo(connection_id, row["auth"], row["auth_name"], row["secret_enc"] is not None,
                                 row["source"], row["title"], row["version"]) if row else None

    async def operations(self, connection_id):
        row = self._mine(connection_id)
        return list(row["ops"]) if row else []

    async def set_secret(self, connection_id, auth, auth_name, secret_enc):
        self._w.api_connections[connection_id] |= {"auth": auth, "auth_name": auth_name, "secret_enc": secret_enc}


class FakeApiBridge:
    def __init__(self) -> None:
        self.specs: dict[str, str] = {}
        self.tries: list = []

    def connection_url(self, tenant_id, connection_id):
        return f"http://api-bridge:8500/t/{tenant_id}/c/{connection_id}/mcp"

    def connection_token(self, tenant_id, connection_id):
        return f"tok-{connection_id}"

    async def fetch_spec(self, url):
        if url not in self.specs:
            raise AppError("api_spec_fetch_failed", 422, "x")
        return self.specs[url]

    async def try_operation(self, tenant_id, connection_id, name, arguments):
        self.tries.append((tenant_id, connection_id, name, arguments))
        return '{"kalan": 14}', False


class _FakeToolRules:
    """ToolRuleRepository: kiracıya süzülü; bağlantı silinince kurallar da gider (FK CASCADE gibi)."""

    def __init__(self, world, tenant_id):
        self._w, self._t = world, tenant_id
        self._w.__dict__.setdefault("tool_rules", {})

    def _mine(self):
        return {i: (cid, r) for i, (t, cid, r) in self._w.tool_rules.items()
                if t == self._t and cid in self._w.mcp}

    async def list(self):
        return sorted((r for _, r in self._mine().values()), key=lambda r: r.position)

    async def get(self, rule_id):
        hit = self._mine().get(rule_id)
        return hit[1] if hit else None

    async def create(self, rule, connection_id, actor):
        rule_id = uuid4()
        position = max((r.position for r in await self.list()), default=-1) + 1
        self._w.tool_rules[rule_id] = (self._t, connection_id, replace(rule, id=rule_id, position=position))
        return rule_id

    async def update(self, rule_id, rule, connection_id):
        t, _, old = self._w.tool_rules[rule_id]
        self._w.tool_rules[rule_id] = (t, connection_id, replace(rule, id=rule_id, position=old.position))

    async def delete(self, rule_id):
        if rule_id in self._mine():
            del self._w.tool_rules[rule_id]

    async def reorder(self, ids):
        for i, rule_id in enumerate(ids):
            t, cid, r = self._w.tool_rules[rule_id]
            self._w.tool_rules[rule_id] = (t, cid, replace(r, position=i))


class _FakeSandboxDomains:
    def __init__(self, world, tenant_id):
        self._w, self._t = world, tenant_id
        if not hasattr(world, "sandbox_domains"):
            world.sandbox_domains = {}

    async def list(self):
        return sorted((d for t, d in self._w.sandbox_domains.values() if t == self._t), key=lambda d: d.domain)

    async def add(self, domain, note, actor):
        from datetime import UTC, datetime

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


class _FakeWebhooks:
    """WebhookRepository: kiracıya süzülü (RLS gibi)."""

    def __init__(self, world, tenant_id):
        self._w, self._t = world, tenant_id
        self._w.__dict__.setdefault("webhooks", {})
        self._w.__dict__.setdefault("webhook_deliveries", {})

    def _mine(self):
        return {i: w for i, (t, w) in self._w.webhooks.items() if t == self._t}

    async def list(self):
        return sorted(self._mine().values(), key=lambda w: w.created_at)

    async def get(self, webhook_id):
        return self._mine().get(webhook_id)

    async def create(self, url, events, secret, actor):
        from modules.harness.contract import Webhook
        w = Webhook(uuid4(), url, tuple(events), "active", 0, None, None, None, _now())
        self._w.webhooks[w.id] = (self._t, w)
        self._w.__dict__.setdefault("webhook_secrets", {})[w.id] = secret
        return w.id

    async def delete(self, webhook_id):
        if webhook_id in self._mine():
            del self._w.webhooks[webhook_id]

    async def set_secret(self, webhook_id, secret):
        self._w.webhook_secrets[webhook_id] = secret

    async def activate(self, webhook_id):
        t, w = self._w.webhooks[webhook_id]
        self._w.webhooks[webhook_id] = (t, replace(w, status="active", failures=0))

    async def add_delivery(self, webhook_id, event, payload):
        from modules.harness.contract import Delivery
        d = Delivery(uuid4(), event, "pending", 0, None, _now(), None)
        self._w.webhook_deliveries[d.id] = (self._t, webhook_id, d, payload)
        return d.id

    async def deliveries(self, webhook_id, limit):
        return [d for t, w, d, _ in self._w.webhook_deliveries.values() if t == self._t and w == webhook_id][:limit]


class FakeJobs:
    """`Jobs` portu (H17): iş, kapsamın (uow) işlemine bağlı — kapsam hatayla çıkarsa iş de geri alınır. Aynı kimlikli
    iş ikinci kez girmez (DBOS'un deterministik iş kimliği)."""

    def __init__(self, world: FakeWorld) -> None:
        self._w = world

    async def enqueue(self, job) -> None:
        if self._w.jobs_fail:
            raise RuntimeError("kuyruk yazılamadı")
        if all(j.job_id != job.job_id for j in self._w.jobs):
            self._w.jobs.append(job)


def _queued(world: FakeWorld, workflow: str, *kinds) -> list[tuple]:
    """Kuyruğa giren işlerin argümanları; kimlikler UUID'ye, sayılar int'e döner."""
    def conv(value, kind):
        return UUID(value) if kind is UUID else value
    return [tuple(conv(a, k) for a, k in zip(j.args, kinds, strict=True)) for j in world.jobs if j.workflow == workflow]


def notices(world: FakeWorld) -> list[tuple[str, str, str]]:
    """Kuyruğa giren bildirim işleri: (tür, kayıt, alıcı kullanıcı)."""
    return [tuple(j.args[1:]) for j in world.jobs if j.workflow == "platform.notify"]


async def deliver_notices(world: FakeWorld, notifier, ops_email: str = "", masker=None) -> list[bool]:
    """Bildirim işçisi gibi: kuyruktaki bildirim işlerini sırayla gönderir ve kuyruktan düşer."""
    from modules.platform.services.notification import NotificationService
    service, sent = NotificationService(world, notifier, ops_email, masker), []
    for job in [j for j in world.jobs if j.workflow == "platform.notify"]:
        tenant, kind, ref, user = job.args
        sent.append(await service.send(UUID(tenant), kind, ref, UUID(user) if user else None))
        world.jobs.remove(job)
    return sent


class FakeWebhookQueue:
    """Webhook teslim işleri (`world.jobs` üzerinde görünüm)."""

    def __init__(self, world: FakeWorld) -> None:
        self._w = world

    @property
    def jobs(self) -> list[tuple[UUID, UUID]]:
        return _queued(self._w, "harness.deliver_webhook", UUID, UUID)


class FakeEvalQueue:
    """Değerlendirme işleri (`world.jobs` üzerinde görünüm)."""

    def __init__(self, world: FakeWorld) -> None:
        self._w = world

    @property
    def jobs(self) -> list[tuple[UUID, UUID]]:
        return _queued(self._w, "studio.eval", UUID, UUID)


class FakeIngestQueue:
    """İndeksleme işleri (`world.jobs` üzerinde görünüm) ve sıradaki yerleri."""

    def __init__(self, world: FakeWorld) -> None:
        self._w = world

    @property
    def jobs(self) -> list[tuple[UUID, UUID, int]]:
        return _queued(self._w, "knowledge.ingest", UUID, UUID, int)

    async def positions(self, jobs):
        order = [(d, v) for _, d, v in self.jobs]
        return {j: order.index(j) + 1 for j in jobs if j in order}


class FakeSearchGateway:
    """rag-service yerine: çağrıları kaydeder, sabit bir sonuç döner."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.down = False

    async def search(self, collection_ids, query, top_k, caller_key):
        from hisar_core.errors import AppError
        from modules.knowledge.contract import SearchHit

        if self.down:
            raise AppError("search_unavailable", 502, "kapalı")
        # Kurum ve gruplar istekte yok (SG F0): rag-service anahtardan çözer; testler grubu anahtarın kaydından okur
        self.calls.append({"collection_ids": collection_ids, "query": query, "top_k": top_k, "caller_key": caller_key})
        return [SearchHit("Yıllık izin on dört gündür.", uuid4(), "izin.md", ("İzin", "Madde 3"), 2, 2, 0.0328)]


class FakeChatKeyStore:
    def __init__(self) -> None:
        self.secrets: dict[tuple, str] = {}
        self.ids: dict[tuple, str] = {}

    async def get(self, tenant_id, subject, groups):
        return self.secrets.get((tenant_id, subject, tuple(sorted(groups))))

    async def put(self, tenant_id, subject, groups, key_id, secret, ttl_s):
        k = (tenant_id, subject, tuple(sorted(groups)))
        previous = self.ids.get(k)
        self.secrets[k], self.ids[k] = secret, key_id
        return previous

    async def drop(self, tenant_id, subject, groups):
        self.secrets.pop((tenant_id, subject, tuple(sorted(groups))), None)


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


class FakeUsageSource:
    """UsageSource: istenen takım/etiketleri kaydeder."""

    def __init__(self) -> None:
        self.team_calls: list[str] = []
        self.tag_calls: list[list[str]] = []

    async def team_days(self, team_id, start, end):
        from modules.platform.contract import DayUsage, Metrics

        self.team_calls.append(team_id)
        return [DayUsage(end, Metrics(requests=4, prompt_tokens=40, completion_tokens=10, spend=0.2),
                         {"strong": Metrics(requests=4)}, {})]

    async def tag_totals(self, tags, start, end):
        from modules.platform.contract import Metrics

        self.tag_calls.append(list(tags))
        return {t: Metrics(requests=1) for t in tags}

    async def tag_days(self, tag, start, end):
        from modules.platform.contract import DayUsage, Metrics

        self.tag_calls.append([tag])
        return [DayUsage(end, Metrics(requests=3, prompt_tokens=300, completion_tokens=30, spend=0.5))]


class FakeServiceProbe:
    def __init__(self) -> None:
        self.state = {"gateway": (True, None), "search": (True, None), "agent": (False, None), "ingest": (True, 2)}

    async def check(self):
        return dict(self.state)


class _FakeGeneralAssistant:
    """Genel asistan ayarı (ADR-037): satır yoksa varsayılan."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "general_assistant"):
            world.general_assistant = {}

    async def get(self):
        from modules.studio.contract import GeneralAssistantSettings
        return self._w.general_assistant.get(self._t, GeneralAssistantSettings())

    async def save(self, enabled, instructions, actor):
        from modules.studio.contract import GeneralAssistantSettings
        self._w.general_assistant[self._t] = GeneralAssistantSettings(enabled, instructions, actor, _now())


class _FakePublishRules:
    """Kurumun yayın kuralları (ADR-043): satır yoksa kural yok."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    async def get(self):
        from modules.studio.contract import PublishRules
        return self._w.__dict__.setdefault("publish_rules", {}).get(self._t, PublishRules())

    async def save(self, min_eval_score, require_eval, actor):
        from modules.studio.contract import PublishRules
        self._w.__dict__.setdefault("publish_rules", {})[self._t] = PublishRules(min_eval_score, require_eval, actor,
                                                                                _now())


class _FakeSkills:
    """Kurum skill'leri (ADR-045): kiracıya süzülü; sürümler değişmez, yalnızca eklenir."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        self._rows = world.__dict__.setdefault("tenant_skills", {})          # (tenant, slug) → dict
        self._vers = world.__dict__.setdefault("tenant_skill_versions", {})  # (tenant, slug) → [SkillVersion]

    def _skill(self, slug):
        from modules.studio.contract import TenantSkill
        row = self._rows.get((self._t, slug))
        if row is None:
            return None
        published = next((v for v in self._vers.get((self._t, slug), []) if v.version == row["published"]), None)
        return TenantSkill(slug, row["content"], row["published"], published.content_hash if published else None,
                           row["by"], row["at"], row["changed_by"], row["changed_at"])

    async def list(self):
        return sorted((self._skill(slug) for t, slug in self._rows if t == self._t), key=lambda s: s.content.title)

    async def get(self, slug):
        return self._skill(slug)

    async def count(self):
        return sum(1 for t, _ in self._rows if t == self._t)

    async def create(self, slug, content, actor):
        from hisar_core.errors import AppError
        if (self._t, slug) in self._rows:
            raise AppError("skill_slug_taken", 409, "Bu kısa adla bir skill zaten var")
        self._rows[(self._t, slug)] = {"content": content, "published": None, "by": actor, "at": _now(),
                                       "changed_by": actor, "changed_at": _now()}

    async def update(self, slug, content, actor):
        row = self._rows[(self._t, slug)]
        row.update(content=content, changed_by=actor, changed_at=_now())

    async def delete(self, slug):
        self._rows.pop((self._t, slug), None)
        self._vers.pop((self._t, slug), None)

    async def add_version(self, slug, content, note, warnings, actor):
        from modules.studio.contract import SkillVersion
        versions = self._vers.setdefault((self._t, slug), [])
        v = SkillVersion(len(versions) + 1, content, content.content_hash(), note, warnings, actor, _now())
        versions.append(v)
        self._rows[(self._t, slug)]["published"] = v.version
        return v.version

    async def versions(self, slug):
        return list(reversed(self._vers.get((self._t, slug), [])))

    async def version(self, slug, version):
        return next((v for v in self._vers.get((self._t, slug), []) if v.version == version), None)

    async def published(self):
        out = {}
        for (t, slug), row in self._rows.items():
            if t == self._t and row["published"] is not None:
                v = next(v for v in self._vers[(t, slug)] if v.version == row["published"])
                out[slug] = (v.version, v.content)
        return out

    async def usage(self, slug):
        from modules.studio.contract import SkillUsage
        out = []
        for aid, (t, a) in self._w.assistants.items():
            if t != self._t:
                continue
            snap = self._w.__dict__.get("skill_snapshots", {}).get((aid, a.published_version)) or {}
            entry = snap.get(slug)
            if slug in a.definition.skills or entry is not None:
                out.append(SkillUsage(str(aid), a.name, slug in a.definition.skills,
                                      entry.get("version") if isinstance(entry, dict) else None))
        return out


class _FakeAgentSettings:
    """Kurum talimatı (göç 0034): satır yoksa boş."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "agent_settings"):
            world.agent_settings = {}

    async def get(self):
        from modules.studio.contract import AgentSettings
        return self._w.agent_settings.get(self._t, AgentSettings())

    async def save(self, instructions, actor):
        from modules.studio.contract import AgentSettings
        self._w.agent_settings[self._t] = AgentSettings(instructions, actor, _now())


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
        att = Attachment(uuid4(), filename, doc_type, len(content), truncated, content, created_at=_now())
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
        from dataclasses import replace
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
        from dataclasses import replace
        from datetime import timedelta
        entry = self._w.attachments[attachment_id]
        entry["att"] = replace(entry["att"], raw_key=key, raw_expires_at=_now() + timedelta(hours=ttl_h))


class _FakeGeneratedFiles:
    """Üretilen dosyalar (ADR-042): kiracıya süzülü."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    async def get(self, file_id):
        entry = self._w.__dict__.setdefault("generated_files", {}).get(file_id)
        return entry[1] if entry and entry[0] == self._t else None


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
