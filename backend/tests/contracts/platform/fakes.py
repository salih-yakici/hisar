"""platform sözleşmesinin sahteleri (ANAYASA §9): sözleşme testi bunları gerçek uygulamayla yan yana koşar; modül
testleri (portal sahte dünyası) aynı sahteyi kullanır."""
from __future__ import annotations

import secrets
from collections.abc import Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.org_token import realm_of_slug
from modules.platform.contract import (
    TTL_DAYS,
    ApiKeyIdentity,
    ApprovalRules,
    ChangeRequest,
    Notice,
    PendingApproval,
    Proposal,
    Tenant,
    TenantStatus,
    User,
    notify_job,
)
from modules.platform.domain.api_key import ApiKey
from modules.platform.domain.login import IdentityClaims, LoginState, LogoutClaims, SessionToken
from modules.platform.domain.roles import AccessSources, TenantGroup, TenantRole
from modules.platform.domain.session import SessionData
from tests.contracts.core.fakes import now

if TYPE_CHECKING:
    from tests.portal_api.fakes import FakeWorld


class FakeApprovals:
    """`state` kiracılar arası paylaşılır (gerçek tablolar gibi); her örnek tek kiracının kapsamıdır.
    `admins`: kiracının owner/admin'leri → [(kullanıcı kimliği, subject, e-posta)]."""

    def __init__(self, state: dict, tenant_id: UUID, jobs, audit,
                 admins: Callable[[], list[tuple[UUID, str, str]]]) -> None:
        self._state, self._t, self._jobs, self._audit, self._admins = state, tenant_id, jobs, audit, admins
        state.setdefault("rules", {})
        state.setdefault("requests", {})

    async def admins(self) -> list[tuple[UUID, str, str]]:
        return self._admins()

    async def rules(self) -> ApprovalRules:
        return self._state["rules"].get(self._t, ApprovalRules())

    async def save_rules(self, flags: Mapping[str, bool], actor: str) -> ApprovalRules:
        current = await self.rules()
        new = current.flags() | {k: bool(v) for k, v in flags.items() if k in current.flags()}
        if any(new.values()) and not current.any and len(self._admins()) < 2:
            raise AppError("four_eyes_needs_two_admins", 409, "Dört göz için kurumda en az iki yönetici olmalı")
        self._state["rules"][self._t] = ApprovalRules(**new, changed_by=actor, changed_at=datetime.now(UTC))
        return await self.rules()

    async def propose(self, actor: str, proposal: Proposal) -> PendingApproval:
        admins = self._admins()
        if any(r.status == "pending" and (r.kind, r.target) == (proposal.kind, proposal.target)
               for r in self._mine().values()):
            raise AppError("change_request_exists", 409, "Bu hedef için bekleyen bir onay isteği zaten var")
        email = next((e for _, s, e in admins if s == actor), None)
        now = datetime.now(UTC)
        request = ChangeRequest(uuid4(), proposal.kind, proposal.target, proposal.target_label, proposal.payload,
                                proposal.fingerprint, proposal.summary, proposal.note, actor, email, "pending", None,
                                None, now, None, now + timedelta(days=TTL_DAYS))
        self._state["requests"][request.id] = (self._t, request)
        await self._audit.append("change.requested", str(request.id), actor_type="user",
                                 detail={"by": actor, "kind": proposal.kind, "target": proposal.target})
        for user_id, subject, _email in admins:
            if subject != actor:
                await self._jobs.enqueue(notify_job(self._t, Notice.CHANGE_REQUESTED, str(request.id), user_id))
        return PendingApproval(request)

    async def get(self, request_id: UUID) -> ChangeRequest | None:
        return self._mine().get(request_id)

    async def list(self, pending: bool) -> list[ChangeRequest]:
        rows = [r for r in self._mine().values() if (r.status == "pending") == pending]
        return sorted(rows, key=lambda r: r.created_at, reverse=True)

    async def decide(self, request_id: UUID, status: str, decided_by: str, note: str | None) -> ChangeRequest:
        request = self._mine().get(request_id)
        if request is None:
            raise AppError("not_found", 404, "İstek bulunamadı")
        if request.status == "pending":
            self._state["requests"][request_id] = (self._t, replace(
                request, status=status, decided_by=decided_by, decision_note=note, decided_at=datetime.now(UTC)))
        await self._audit.append(f"change.{status}", str(request_id), actor_type="user",
                                 detail={"by": decided_by, "kind": request.kind, "requested_by": request.requested_by})
        if status in ("approved", "rejected") and request.requester_email:
            await self._jobs.enqueue(notify_job(self._t, Notice.CHANGE_DECIDED, str(request_id)))
        return self._mine()[request_id]

    def _mine(self) -> dict[UUID, ChangeRequest]:
        return {i: r for i, (t, r) in self._state["requests"].items() if t == self._t}


class FakeTenantTimezones:
    """`TenantTimezones` (DZ3 A5): kurumun dilimi; ayarlanmamış kurumda kurulum varsayılanı."""

    def __init__(self, zones: Mapping[UUID, str] | None = None) -> None:
        self.zones = dict(zones or {})

    async def timezone(self, tenant_id: UUID) -> str:
        from hisar_core.config import get_settings
        return self.zones.get(tenant_id) or get_settings().default_timezone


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


class FakeGuardrails:
    """GuardrailRepository: kiracı başına tek satır (RLS gibi süzülü)."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def get(self):
        return self._w.guardrails.get(self._t)

    async def save(self, settings, pack_version, updated_by):
        applied = now()
        self._w.guardrails[self._t] = (settings, applied)
        return applied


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


class FakeUsers:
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


class FakeTenants:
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


class FakeIdempotency:
    """`Idempotency` (Postgres: `idempotency_keys`): `world.idempotency_expired` süresi (24 sa) dolmuş sayılan
    anahtarlar — ayırmada yokmuş gibi, `purge_expired` siler."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id
        self._expired: set = world.__dict__.setdefault("idempotency_expired", set())

    async def reserve(self, scope: str, key: str, request_hash: str) -> dict | None:
        if (self._t, scope, key) in self._expired:
            self._expired.discard((self._t, scope, key))
            self._w.idempotency.pop((self._t, scope, key), None)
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

    async def purge_expired(self) -> int:
        mine = [k for k in self._expired if k[0] == self._t]
        for k in mine:
            self._expired.discard(k)
            self._w.idempotency.pop(k, None)
        return len(mine)


class FakeBilling:
    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    async def get(self):
        from modules.platform.domain.billing import Billing
        return getattr(self._w, "billing", {}).get(self._t, Billing())


class FakeSso:
    """SsoRepository (ADR-034): kurum başına tek satır; alan adı kurumlar arası tekil."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    def _put(self, **changes) -> None:
        cfg, secret = self._w.sso[self._t]
        secret = changes.pop("secret", secret)
        self._w.sso[self._t] = (replace(cfg, updated_at=now(), **changes), secret)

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
                        cfg.live if cfg else False, cfg.enabled if cfg else True, updated_at=now())
        self._w.sso[self._t] = (new, secret)
        return new

    async def mark_verified(self):
        self._put(domain_verified_at=now())

    async def submit(self, actor):
        from modules.platform.domain.sso import SsoStatus
        self._put(status=SsoStatus.SUBMITTED, submitted_by=actor, submitted_at=now(), review_note=None)

    async def review(self, approved, actor, note):
        from modules.platform.domain.sso import SsoStatus
        cfg, _ = self._w.sso[self._t]
        self._put(status=SsoStatus.APPROVED if approved else SsoStatus.REJECTED, reviewed_by=actor,
                  reviewed_at=now(), review_note=note, has_secret=False, secret=None, live=cfg.live or approved)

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


class FakeLimitHistory:
    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    async def recent(self, limit):
        rows = [{"key": r, "detail": d, "created_at": now()} for t, a, r, d in self._w.audit
                if t == self._t and a == "limit.changed"]
        return list(reversed(rows))[:limit]


class FakeAudit:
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
            out.append(AuditRow(row_id, now(), action, self._w.audit_users.get(i), resource, detail))
            if len(out) >= limit:
                break
        return out

    async def recent(self, limit, exclude_prefixes=()):
        mine = [a for t, a, _, _ in self._w.audit if t == self._t and not a.startswith(tuple(exclude_prefixes))]
        return [(a, now()) for a in reversed(mine)][:limit]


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


class FakeTenantGuard:
    """`TenantGuard`: kurum → (durum, LiteLLM takımı)."""

    def __init__(self, bindings: dict | None = None) -> None:
        self.bindings: dict[UUID, tuple[str, str | None]] = bindings or {}

    async def binding(self, tenant_id: UUID) -> tuple[str, str | None] | None:
        return self.bindings.get(tenant_id)


class FakeApiKeys:
    """`ApiKeys` (`LiteLLMApiKeys`'in anlamı): anahtar → LiteLLM kaydı (takım, meta veri, engel, bütçe / harcama);
    bağ takımla kurulur (meta verideki kurum bir iddiadır), kurum etkin olmalı."""

    def __init__(self, guard: FakeTenantGuard) -> None:
        self.guard, self.keys = guard, {}

    def add(self, key: str, team: str | None, metadata: dict, *, alias: str | None = None, blocked: bool = False,
            max_budget: float | None = None, spend: float = 0.0) -> None:
        self.keys[key] = {"team_id": team, "metadata": metadata, "key_alias": alias, "blocked": blocked,
                          "max_budget": max_budget, "spend": spend}

    async def authenticate(self, key: str) -> ApiKeyIdentity:
        info = self.keys.get(key)
        if info is None:
            raise AppError("invalid_api_key", 401, "API anahtarı geçersiz")
        if info["blocked"]:
            raise AppError("invalid_api_key", 401, "API anahtarı engellenmiş")
        try:
            tenant_id = UUID(str(info["metadata"].get("tenant_id")))
        except ValueError:
            raise AppError("key_not_bound_to_tenant", 403, "Anahtar bir kiracıya bağlı değil") from None
        binding = await self.guard.binding(tenant_id)
        if binding is None or info["team_id"] is None or binding[1] != info["team_id"]:
            raise AppError("key_not_bound_to_tenant", 403, "Anahtar bir kiracıya bağlı değil")
        if binding[0] != "active":
            raise AppError("tenant_not_active", 403, "Kiracı hesabı etkin değil")
        budget = info["max_budget"]
        return ApiKeyIdentity(key, tenant_id, info["team_id"], info["key_alias"], dict(info["metadata"]),
                              budget is not None and info["spend"] >= budget)
