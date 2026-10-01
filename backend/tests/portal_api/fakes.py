"""portal_api port'larının bellek içi sahteleri (docs/14: port sözleşmesine uyar)."""
import secrets
from contextlib import asynccontextmanager
from dataclasses import replace
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from portal_api.domain.login import IdentityClaims, LoginState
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

    def logout_url(self) -> str:
        return "https://idp.test/logout"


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
    """Kiracılar + kullanıcılar + dizin: TenantDirectory ve TenantScope'u birlikte sağlar."""

    def __init__(self) -> None:
        self.tenants: dict[UUID, Tenant] = {}
        self.users: dict[UUID, dict[str, User]] = {}
        self.requested_by: dict[UUID, str] = {}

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

    async def pending_for_subject(self, subject: str) -> DirectoryEntry | None:
        for tid, sub in self.requested_by.items():
            t = self.tenants[tid]
            if sub == subject and t.status in (TenantStatus.PENDING_APPROVAL, TenantStatus.PROVISIONING,
                                               TenantStatus.REJECTED):
                return DirectoryEntry(t.id, t.slug, t.status)
        return None

    async def active_count(self) -> int:
        return sum(t.status is TenantStatus.ACTIVE for t in self.tenants.values())

    # TenantScope
    @asynccontextmanager
    async def __call__(self, tenant_id: UUID):
        yield _FakeUoW(self, tenant_id)


class _FakeUoW:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self.users = _FakeUsers(world, tenant_id)
        self.tenants = _FakeTenants(world, tenant_id)

    async def effective_limits(self):
        return dict(PLATFORM_LIMITS)


class _FakeUsers:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def get_by_subject(self, subject: str) -> User | None:
        return self._w.users.get(self._t, {}).get(subject)   # yalnızca kendi kiracısı (RLS gibi)

    async def record_login(self, subject: str, email: str) -> User:
        users = self._w.users.setdefault(self._t, {})
        existing = users.get(subject)
        users[subject] = replace(existing, email=email) if existing else User(
            uuid4(), self._t, subject, email, Role.MEMBER, ())
        return users[subject]


class _FakeTenants:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def get(self) -> Tenant | None:
        return self._w.tenants.get(self._t)


def claims(subject: str, *orgs: str, verified: bool = True) -> IdentityClaims:
    return IdentityClaims(subject, f"{subject}@test", verified, tuple(orgs))
