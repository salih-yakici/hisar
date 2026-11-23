"""Keycloak OIDC girişi (ADR-013, ADR-029; M6: iki akış birleşti): yönlendirme → geri dönüş → oturum → çıkış.

Ortak korumalar tek yerde: başlatma ve geri dönüşte ayrı hız sınırı kovaları (Ö6, IPv6 /64), giriş CSRF'i (tarayıcı
bağlama çerezi = state, security Z1), tek kullanımlık state, nonce ve PKCE (IdP adaptörü). Kime oturum açılacağı
politikadadır (`login_policies`): portal (kurum üyeliği, SSO) ya da operatör konsolu (rol + ikinci etken).
"""
from __future__ import annotations

import hmac
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

from hisar_core.errors import AppError
from hisar_core.ratelimit import PER_MINUTE, RateBucket
from modules.platform.domain.client_ip import rate_bucket
from modules.platform.domain.login import IdentityClaims, LoginState
from modules.platform.domain.session import SessionData
from modules.platform.domain.sso import idp_alias
from modules.platform.ports import IdentityProvider, IdentityProviders, LoginStateStore, RateLimiter, SessionStore

# Giriş başlatma ve geri dönüş ayrı kovalar (Ö6); adet aynı kısıttan
LOGIN_BUCKET = RateBucket("login", PER_MINUTE, "login_per_minute_per_ip")
CALLBACK_BUCKET = RateBucket("callback", PER_MINUTE, "login_per_minute_per_ip")


class SingleRealm:
    """Tek realm'li giriş (operatör konsolu): bütün akış aynı sağlayıcıda; bileşim kurar (LoginService tek tür alır)."""

    def __init__(self, idp: IdentityProvider) -> None:
        self._idp, self.base_realm = idp, ""

    def for_realm(self, realm: str) -> IdentityProvider:
        return self._idp

    def realm_of_token(self, token: str) -> str:
        return ""

    def realm_of_slug(self, slug: str) -> str:
        return ""

    def token_expiry(self, token: str) -> int:
        return 0


@dataclass(frozen=True)
class LoginStart:
    """Keycloak'a yönlendirme + tarayıcıya bağlanacak değer (giriş CSRF'i, security Z1)."""

    authorize_url: str
    browser_binding: str


class LoginPolicy(Protocol):
    unauthenticated: str          # oturum yokken ileti (401)

    async def open_session(self, claims: IdentityClaims, client_ip: str) -> SessionData:
        """Doğrulanmış kimlikten oturum; kabul edilmeyen kimlikte AppError."""
        ...

    async def on_logout(self, session: SessionData, *, backchannel: bool = False) -> None: ...


class LoginService:
    def __init__(self, idp: IdentityProviders, sessions: SessionStore,
                 login_states: LoginStateStore, limiter: RateLimiter, login_per_minute: int, policy: LoginPolicy,
                 resolve_realm: Callable[[str], Awaitable[str | None]] | None = None,
                 resolve_sso: Callable[[str], Awaitable[str | None]] | None = None) -> None:
        """`idp`: realm başına sağlayıcılar (portal, YT1; operatörde `SingleRealm`). `resolve_realm`: e-postadan
        kurumun kısa adı (girişte kurum bulma; bulamazsa başvuru realm'i)."""
        self._idps = idp
        self._sessions, self._login_states = sessions, login_states
        self._limiter, self._login_limit, self._policy = limiter, login_per_minute, policy
        self._resolve, self._resolve_sso = resolve_realm, resolve_sso

    async def begin_login(self, next_path: str | None, client_ip: str, *, register: bool = False,
                          lang: str = "tr", email: str | None = None) -> LoginStart:
        await self._throttle(LOGIN_BUCKET, client_ip)
        realm, idp_hint = self._idps.base_realm, None
        if email and not register and self._resolve is not None:
            address = email.strip().lower()
            slug = await self._resolve(address)
            if slug:
                realm = self._idps.realm_of_slug(slug)
                # Alan adı kurumun canlı SSO'suysa doğrudan kurumun sağlayıcısına (kurum realm'inde, kc_idp_hint)
                if self._resolve_sso is not None and await self._resolve_sso(address) == slug:
                    idp_hint = idp_alias(slug)
        login = LoginState.new(next_path, realm)
        await self._login_states.put(login)
        url = self._idps.for_realm(realm).authorization_url(login, register=register, lang=lang,
                                                             login_hint=email or None, idp_hint=idp_hint)
        return LoginStart(url, login.oidc_state)

    async def complete_login(self, code: str, state: str, browser_binding: str | None, client_ip: str,
                             previous_session: str | None = None) -> tuple[str, str]:
        """Oturum kimliği ve gidilecek göreli yolu döner.

        `browser_binding`: girişi başlatan tarayıcının çerezi. Yoksa veya `state` ile eşleşmiyorsa
        bu geri dönüş başka bir tarayıcıda başlatılmıştır (giriş CSRF'i) — reddedilir.
        """
        await self._throttle(CALLBACK_BUCKET, client_ip)
        if not browser_binding or not hmac.compare_digest(browser_binding, state):
            raise AppError("invalid_login_state", 400, "Giriş bu tarayıcıda başlatılmadı; yeniden dene")
        login = await self._login_states.pop(state)
        if login is None:
            raise AppError("invalid_login_state", 400, "Giriş oturumu geçersiz veya süresi dolmuş; yeniden dene")
        claims = await self._idps.for_realm(login.realm).exchange_code(code, login)
        session = await self._policy.open_session(claims, client_ip)
        if previous_session:     # yeniden girişte eski oturum yaşamaya devam etmesin
            await self._sessions.delete(previous_session)
        return await self._sessions.create(session), login.next_path

    async def session(self, session_id: str | None) -> SessionData:
        data = await self._sessions.get(session_id) if session_id else None
        if data is None:
            raise AppError("not_authenticated", 401, self._policy.unauthenticated)
        return data

    async def logout(self, session_id: str | None) -> str:
        """Oturumu siler; Keycloak çıkış adresi id_token_hint taşır (Z3)."""
        session = await self._sessions.get(session_id) if session_id else None
        if session_id:
            await self._sessions.delete(session_id)
        if session is not None:
            await self._policy.on_logout(session)
        idp = self._idps.for_realm(session.realm if session else "")
        return idp.logout_url(session.id_token if session else None)

    async def backchannel_logout(self, logout_token: str) -> int:
        """Keycloak'tan gelen arka kanal çıkışı: o Keycloak oturumuna (yoksa kullanıcıya) bağlı oturumlar silinir
        (Z2). Silinen oturum sayısı."""
        claims = await self._idps.for_realm(self._idps.realm_of_token(logout_token)).verify_logout_token(logout_token)
        if claims.idp_session_id:
            revoked = await self._sessions.revoke(idp_session_id=claims.idp_session_id)
        else:
            revoked = await self._sessions.revoke(subject=claims.subject)
        for session in revoked:     # iptal kurumun denetim kaydında (Y11)
            await self._policy.on_logout(session, backchannel=True)
        return len(revoked)

    async def _throttle(self, bucket: RateBucket, client_ip: str) -> None:
        """Giriş başlatma ve geri dönüş ayrı kovalar (Ö6): biri doldu diye diğeri kilitlenmez; IPv6 /64 (Ö6)."""
        if not await self._limiter.hit(bucket.key(rate_bucket(client_ip)), self._login_limit, bucket.window_s):
            raise AppError("rate_limited", 429, "Çok fazla giriş denemesi; bir dakika sonra tekrar dene")
