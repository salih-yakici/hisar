import hmac
from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.platform.domain.client_ip import rate_bucket
from modules.platform.domain.login import IdentityClaims, LoginState
from modules.platform.domain.session import SessionData
from modules.platform.domain.sso import email_domain, mapped_groups, slug_of_alias
from modules.platform.ports import (
    IdentityProvider,
    LoginStateStore,
    PlatformScope,
    RateLimiter,
    SessionStore,
    TenantDirectory,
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
        scope: PlatformScope,
        limiter: RateLimiter,
        platform_limits: Mapping[Limit, int],
    ) -> None:
        self._idp, self._sessions, self._login_states = idp, sessions, login_states
        self._directory, self._scope, self._limiter = directory, scope, limiter
        self._login_limit = platform_limits[Limit.LOGIN_PER_MINUTE_PER_IP]

    async def begin_login(self, next_path: str | None, register: bool, client_ip: str, lang: str = "tr") -> LoginStart:
        await self._throttle("login", client_ip)
        login = LoginState.new(next_path)
        await self._login_states.put(login)
        return LoginStart(self._idp.authorization_url(login, register=register, lang=lang), login.state)

    async def complete_login(self, code: str, state: str, browser_binding: str | None, client_ip: str,
                             previous_session: str | None = None) -> tuple[str, str]:
        """Oturum kimliği ve gidilecek göreli yolu döner.

        `browser_binding`: girişi başlatan tarayıcının çerezi. Yoksa veya `state` ile eşleşmiyorsa
        bu geri dönüş başka bir tarayıcıda başlatılmıştır (giriş CSRF'i) — reddedilir.
        """
        await self._throttle("callback", client_ip)
        if not browser_binding or not hmac.compare_digest(browser_binding, state):
            raise AppError("invalid_login_state", 400, "Giriş bu tarayıcıda başlatılmadı; yeniden dene")
        login = await self._login_states.pop(state)
        if login is None:
            raise AppError("invalid_login_state", 400, "Giriş oturumu geçersiz veya süresi dolmuş")

        claims = await self._idp.exchange_code(code, login)
        tenant_id = await self._resolve_tenant(claims)
        if tenant_id is not None:
            async with self._scope(tenant_id) as uow:
                user = await uow.users.touch_login(claims.subject, claims.email)
                if user is None:
                    tenant_id = None   # izdüşüm ile tablo ayrışmışsa güvenli taraf: kiracısız
                else:
                    await uow.audit.append("auth.login", resource=str(user.id), actor_type="user",
                                           user_id=user.id, detail={"ip": client_ip})

        if previous_session:     # yeniden girişte eski oturum yaşamaya devam etmesin
            await self._sessions.delete(previous_session)
        session_id = await self._sessions.create(SessionData(
            claims.subject, claims.email, claims.email_verified, tenant_id,
            idp_session_id=claims.idp_session_id, id_token=claims.id_token,
        ))
        return session_id, login.next_path

    async def logout(self, session_id: str | None) -> str:
        """Portal oturumunu siler; Keycloak çıkış adresi id_token_hint taşır (Z3)."""
        session = await self._sessions.get(session_id) if session_id else None
        if session_id:
            await self._sessions.delete(session_id)
        if session and session.tenant_id:
            async with self._scope(session.tenant_id) as uow:
                user = await uow.users.get_by_subject(session.subject)
                if user:
                    await uow.audit.append("auth.logout", resource=str(user.id), actor_type="user",
                                           user_id=user.id)
        return self._idp.logout_url(session.id_token if session else None)

    async def backchannel_logout(self, logout_token: str) -> int:
        """Keycloak'tan gelen arka kanal çıkışı: o Keycloak oturumuna (yoksa kullanıcıya) bağlı
        portal oturumları silinir (Z2). Silinen oturum sayısı."""
        claims = await self._idp.verify_logout_token(logout_token)
        if claims.idp_session_id:
            return await self._sessions.revoke(idp_session_id=claims.idp_session_id)
        return await self._sessions.revoke(subject=claims.subject)

    async def _resolve_tenant(self, claims: IdentityClaims) -> UUID | None:
        """Üyelik users tablosundan (ADR-015); token'daki organizasyon talebi üyelik vermez.
        Askıdaki kiracı da bağlanır; erişim kararı (tenant_not_active) istekte verilir.

        Kurum SSO'su (ADR-034): giriş kurumun kendi sağlayıcısından geldiyse (Keycloak'ın `identity_provider`
        notu) kişi o kuruma bağlanır — ilk girişte üye olarak oluşturulur, grupları eşlemeden gelir."""
        if not claims.email_verified:
            return None   # Y1 ek savunma: realm ayarı kapansa bile doğrulanmamış e-posta kiracıya girmez
        entry = await self._directory.tenant_for_subject(claims.subject)
        sso_slug = slug_of_alias(claims.idp_alias)
        if sso_slug is None:
            return entry.tenant_id if entry else None
        target = await self._directory.by_org_alias(sso_slug)
        if target is None or (entry is not None and entry.tenant_id != target.tenant_id):
            return None   # başka kurumun sağlayıcısıyla gelen üye: hiçbir kuruma bağlanmaz
        return await self._sso_member(target.tenant_id, claims)

    async def _sso_member(self, tenant_id: UUID, claims: IdentityClaims) -> UUID | None:
        async with self._scope(tenant_id) as uow:
            cfg = await uow.sso.get()
            if cfg is None or not cfg.live or not cfg.enabled:
                return None
            if email_domain(claims.email) != cfg.domain:
                await uow.audit.append("auth.sso_refused", actor_type="system",
                                       detail={"reason": "domain", "domain": email_domain(claims.email)})
                return None
            groups = mapped_groups(claims.idp_groups, cfg.group_map) if cfg.group_map else None
            user = await uow.users.get_by_subject(claims.subject)
            if user is None:
                limits = await uow.effective_limits()
                if len(await uow.users.list()) >= limits[Limit.USERS_PER_TENANT]:
                    await uow.audit.append("auth.sso_refused", actor_type="system", detail={"reason": "user_limit"})
                    return None
                try:
                    user = await uow.users.create(claims.subject, claims.email, Role.MEMBER, groups or ())
                except AppError:
                    return None    # e-posta başka bir hesapla kurumda ya da başka kurumda üye
                await uow.audit.append("user.sso_joined", resource=str(user.id), actor_type="system",
                                       user_id=user.id, detail={"groups": list(user.groups)})
            elif groups is not None and user.groups != groups:
                await uow.users.update(user.id, user.role, groups)
                await uow.audit.append("user.sso_groups_synced", resource=str(user.id), actor_type="system",
                                       user_id=user.id, detail={"groups": list(groups)})
        return tenant_id

    async def _throttle(self, kind: str, client_ip: str) -> None:
        """Giriş başlatma ve geri dönüş ayrı kovalar (Ö6): biri doldu diye diğeri kilitlenmez; IPv6 /64 (Ö6)."""
        if not await self._limiter.hit(f"{kind}:{rate_bucket(client_ip)}", self._login_limit, 60):
            raise AppError("rate_limited", 429, "Çok fazla giriş denemesi; bir dakika sonra tekrar dene")
