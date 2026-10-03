"""portal_api port'larının bellek içi sahteleri (docs/14: port sözleşmesine uyar)."""
from __future__ import annotations

import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from dataclasses import replace
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from portal_api.domain.api_key import ApiKey
from portal_api.domain.login import IdentityClaims, LoginState, LogoutClaims
from portal_api.domain.session import SessionData
from portal_api.domain.tenant import DirectoryEntry, Tenant, TenantStatus, User

PLATFORM_LIMITS = {Limit.LOGIN_PER_MINUTE_PER_IP: 10, Limit.REQUEST_OUTPUT_TOKENS: 8000}


class FakeIdP:
    """Kod → kimlik eşlemesi. `issue` ile bir kod üretilir, Keycloak'ın döndüreceği kimliği taşır."""

    def __init__(self) -> None:
        self._codes: dict[str, tuple[IdentityClaims, str]] = {}
        self.authorized: list[tuple[LoginState, bool]] = []

    def authorization_url(self, login: LoginState, register: bool) -> str:
        self.authorized.append((login, register))
        return f"https://idp.test/auth?state={login.state}&register={register}"

    def issue(self, claims: IdentityClaims, nonce: str) -> str:
        code = secrets.token_hex(8)
        self._codes[code] = (claims, nonce)
        return code

    async def exchange_code(self, code: str, login: LoginState) -> IdentityClaims:
        claims, nonce = self._codes.pop(code, (None, None))
        if claims is None or nonce != login.nonce:
            raise AppError("invalid_login_state", 400, "x")
        return claims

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

    async def create(self, data: SessionData) -> str:
        sid = secrets.token_urlsafe(16)
        self.data[sid] = data
        return sid

    async def get(self, session_id: str) -> SessionData | None:
        return self.data.get(session_id)

    async def delete(self, session_id: str) -> None:
        self.data.pop(session_id, None)

    async def revoke(self, *, idp_session_id: str | None = None, subject: str | None = None) -> int:
        doomed = [sid for sid, d in self.data.items()
                  if (idp_session_id and d.idp_session_id == idp_session_id) or (subject and d.subject == subject)]
        for sid in doomed:
            del self.data[sid]
        return len(doomed)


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


class FakeWorld:
    """Kiracılar + kullanıcılar + dizin: TenantDirectory ve TenantScope'u birlikte sağlar.

    Gerçek UoW gibi: kapsam hata ile çıkarsa o kapsamdaki yazımlar geri alınır.
    """

    def __init__(self) -> None:
        self.tenants: dict[UUID, Tenant] = {}
        self.users: dict[UUID, dict[str, User]] = {}
        self.requested_by: dict[UUID, str] = {}
        self.audit: list[tuple[UUID, str, str | None, dict]] = []
        self.idempotency: dict[tuple[UUID, str, str], tuple[str, dict | None]] = {}
        self.keys_per_tenant = 50
        self.users_per_tenant = 50
        self.org_ids: dict[UUID, str] = {}
        self.team_ids: dict[UUID, str] = {}

    def add_tenant(self, slug: str, status=TenantStatus.ACTIVE, requested_by: str | None = None) -> Tenant:
        t = Tenant(uuid4(), slug.title(), slug, status)
        self.tenants[t.id] = t
        self.users[t.id] = {}
        if requested_by:
            self.requested_by[t.id] = requested_by
        return t

    def add_user(self, tenant: Tenant, subject: str, role=Role.MEMBER, groups=()) -> User:
        u = User(uuid4(), tenant.id, subject, f"{subject}@test", role, tuple(groups))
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

    async def signup_for_subject(self, subject: str) -> DirectoryEntry | None:
        for tid in reversed(list(self.requested_by)):        # son başvuru
            if self.requested_by[tid] == subject:
                t = self.tenants[tid]
                return DirectoryEntry(t.id, t.slug, t.status)
        return None

    async def active_count(self) -> int:
        return sum(t.status is TenantStatus.ACTIVE for t in self.tenants.values())

    # TenantScope — hata olursa yazımlar geri alınır (işlem semantiği)
    @asynccontextmanager
    async def __call__(self, tenant_id: UUID):
        snapshot = (dict(self.tenants), {k: dict(v) for k, v in self.users.items()},
                    dict(self.requested_by), list(self.audit), dict(self.org_ids), dict(self.team_ids),
                    dict(self.idempotency))
        try:
            yield _FakeUoW(self, tenant_id)
        except BaseException:
            (self.tenants, self.users, self.requested_by, self.audit,
             self.org_ids, self.team_ids, self.idempotency) = snapshot
            raise


class _FakeUoW:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w = world
        self.users = _FakeUsers(world, tenant_id)
        self.tenants = _FakeTenants(world, tenant_id)
        self.audit = _FakeAudit(world, tenant_id)
        self.idempotency = _FakeIdempotency(world, tenant_id)

    async def effective_limits(self):
        return {**PLATFORM_LIMITS, Limit.KEY_CREATE_PER_DAY: 10, Limit.KEYS_PER_TENANT: self._w.keys_per_tenant,
                Limit.INVITES_PER_DAY: 20, Limit.USERS_PER_TENANT: self._w.users_per_tenant}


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
        if any(subject in us for tid, us in self._w.users.items() if tid != self._t):
            raise AppError("user_in_other_tenant", 409, "x")     # tenant_members PK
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

    async def with_role(self, role: Role) -> list[User]:
        return [u for u in self._mine().values() if u.role is role]

    async def lock_owners(self) -> int:
        return len(await self.with_role(Role.OWNER))

    async def touch_login(self, subject: str, email: str) -> User | None:
        u = self._mine().get(subject)
        if u is None:
            return None              # ADR-015: satır oluşturmaz
        self._mine()[subject] = replace(u, email=email)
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

    async def set_idp_org(self, org_id: str) -> None:
        self._w.org_ids[self._t] = org_id

    async def release_slug(self) -> None:
        t = self._w.tenants[self._t]
        self._w.tenants[self._t] = replace(t, slug=f"{t.slug}~reddedildi~{str(t.id)[:8]}")

    async def set_litellm_team(self, team_id: str) -> None:
        self._w.team_ids[self._t] = team_id

    async def litellm_team(self) -> str | None:
        return self._w.team_ids.get(self._t)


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


class _FakeAudit:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def append(self, action, resource=None, detail=None, actor_type="system", user_id=None) -> None:
        self._w.audit.append((self._t, action, resource, detail or {}))


class FakeOrgs:
    """OrganizationAdmin: idempotentliği gerçekçi taklit eder; `fail_once` ile yarıda keser."""

    def __init__(self) -> None:
        self.orgs: dict[str, str] = {}
        self.members: dict[str, set[str]] = {}
        self.create_calls = 0

    async def ensure_org(self, alias: str, name: str) -> str:
        if alias not in self.orgs:
            self.create_calls += 1
            self.orgs[alias] = f"org-{alias}"
            self.members[self.orgs[alias]] = set()
        return self.orgs[alias]

    async def ensure_member(self, org_id: str, user_id: str) -> None:
        self.members[org_id].add(user_id)


class FakeTeams:
    def __init__(self) -> None:
        self.teams: dict[UUID, str] = {}
        self.create_calls = 0
        self.fail_next = False
        self.suspended: set[str] = set()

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
        self.broken = broken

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


def claims(subject: str, *orgs: str, verified: bool = True, sid: str | None = None) -> IdentityClaims:
    return IdentityClaims(subject, f"{subject}@test", verified, tuple(orgs),
                          idp_session_id=sid or f"sid-{subject}", id_token=f"idtok-{subject}")


class FakeIdentityUsers:
    """IdentityUsers: e-posta → Keycloak id; hangi hesap için e-posta gittiğini kaydeder."""

    def __init__(self) -> None:
        self.accounts: dict[str, str] = {}
        self.unverified: set[str] = set()
        self.reclaimed: list[str] = []
        self.emails_sent: list[str] = []

    def existing(self, email: str, verified: bool = True) -> str:
        self.accounts[email] = f"kc-{email.split('@')[0]}"
        if not verified:
            self.unverified.add(email)
        return self.accounts[email]

    async def ensure_user(self, email: str) -> tuple[str, bool]:
        if email in self.accounts and email not in self.unverified:
            return self.accounts[email], False
        if email in self.accounts:          # Y1: doğrulanmamış hesap sıfırlanır
            self.reclaimed.append(self.accounts[email])
            return self.accounts[email], True
        return self.existing(email), True

    async def send_setup_email(self, user_id: str) -> None:
        self.emails_sent.append(user_id)


class FakeApiKeyGateway:
    """ApiKeyGateway: LiteLLM'in davranışını taklit eder (ad tüm sistemde benzersiz, özetle erişim)."""

    def __init__(self) -> None:
        self.keys: dict[str, ApiKey] = {}
        self.aliases: set[str] = set()
        self.create_calls = 0
        self.fail_next = False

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
                     0.0, False, datetime.now(timezone.utc))
        self.keys[key.id] = key
        return key, secret

    async def delete_key(self, key_id: str) -> None:
        self.keys.pop(key_id, None)
