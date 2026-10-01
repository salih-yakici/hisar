import hmac
from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from portal_api.domain.login import IdentityClaims, LoginState
from portal_api.domain.session import SessionData
from portal_api.ports import (
    IdentityProvider,
    LoginStateStore,
    RateLimiter,
    SessionStore,
    TenantDirectory,
    TenantScope,
)


@dataclass(frozen=True)
class LoginStart:
    """Keycloak'a yönlendirme + tarayıcıya bağlanacak değer (giriş CSRF'i, security Z1)."""

    authorize_url: str
    browser_binding: str


class AuthService:
    """Keycloak OIDC girişi (ADR-013): yönlendirme → geri dönüş → oturum."""

    def __init__(
        self,
        idp: IdentityProvider,
        sessions: SessionStore,
        login_states: LoginStateStore,
        directory: TenantDirectory,
        scope: TenantScope,
        limiter: RateLimiter,
        platform_limits: Mapping[Limit, int],
    ) -> None:
        self._idp, self._sessions, self._login_states = idp, sessions, login_states
        self._directory, self._scope, self._limiter = directory, scope, limiter
        self._login_limit = platform_limits[Limit.LOGIN_PER_MINUTE_PER_IP]

    async def begin_login(self, next_path: str | None, register: bool, client_ip: str) -> LoginStart:
        await self._throttle(client_ip)
        login = LoginState.new(next_path)
        await self._login_states.put(login)
        return LoginStart(self._idp.authorization_url(login, register=register), login.state)

    async def complete_login(self, code: str, state: str, browser_binding: str | None, client_ip: str,
                             previous_session: str | None = None) -> tuple[str, str]:
        """Oturum kimliği ve gidilecek göreli yolu döner.

        `browser_binding`: girişi başlatan tarayıcının çerezi. Yoksa veya `state` ile eşleşmiyorsa
        bu geri dönüş başka bir tarayıcıda başlatılmıştır (giriş CSRF'i) — reddedilir.
        """
        await self._throttle(client_ip)
        if not browser_binding or not hmac.compare_digest(browser_binding, state):
            raise AppError("invalid_login_state", 400, "Giriş bu tarayıcıda başlatılmadı; yeniden dene")
        login = await self._login_states.pop(state)
        if login is None:
            raise AppError("invalid_login_state", 400, "Giriş oturumu geçersiz veya süresi dolmuş")

        claims = await self._idp.exchange_code(code, login)
        tenant_id = await self._resolve_tenant(claims)
        if tenant_id is not None:
            async with self._scope(tenant_id) as uow:
                await uow.users.record_login(claims.subject, claims.email)

        if previous_session:     # yeniden girişte eski oturum yaşamaya devam etmesin
            await self._sessions.delete(previous_session)
        session_id = await self._sessions.create(
            SessionData(claims.subject, claims.email, claims.email_verified, tenant_id)
        )
        return session_id, login.next_path

    async def logout(self, session_id: str | None) -> str:
        if session_id:
            await self._sessions.delete(session_id)
        return self._idp.logout_url()

    async def _resolve_tenant(self, claims: IdentityClaims) -> UUID | None:
        """Organizasyon kısa adı = kiracı slug'ı. Etkin olmayan kiracı da bağlanır;
        erişim kararı (tenant_not_active) istekte verilir ki /auth/me durumu gösterebilsin."""
        if len(claims.org_aliases) > 1:
            raise AppError("multiple_tenants", 409, "Hesabın birden fazla kuruma bağlı")
        if not claims.org_aliases:
            return None
        entry = await self._directory.by_org_alias(claims.org_aliases[0])
        return entry.tenant_id if entry else None

    async def _throttle(self, client_ip: str) -> None:
        if not await self._limiter.hit(f"login:{client_ip}", self._login_limit, 60):
            raise AppError("rate_limited", 429, "Çok fazla giriş denemesi; bir dakika sonra tekrar dene")
