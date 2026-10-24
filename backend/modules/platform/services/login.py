"""Keycloak OIDC girişi (ADR-013, ADR-029; M6: iki akış birleşti): yönlendirme → geri dönüş → oturum → çıkış.

Ortak korumalar tek yerde: başlatma ve geri dönüşte ayrı hız sınırı kovaları (Ö6, IPv6 /64), giriş CSRF'i (tarayıcı
bağlama çerezi = state, security Z1), tek kullanımlık state, nonce ve PKCE (IdP adaptörü). Kime oturum açılacağı
politikadadır (`login_policies`): portal (kurum üyeliği, SSO) ya da operatör konsolu (rol + ikinci etken).
"""
from __future__ import annotations

import hmac
from dataclasses import dataclass
from typing import Protocol

from hisar_core.errors import AppError
from modules.platform.domain.client_ip import rate_bucket
from modules.platform.domain.login import IdentityClaims, LoginState
from modules.platform.domain.session import SessionData
from modules.platform.ports import IdentityProvider, LoginStateStore, RateLimiter, SessionStore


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
    def __init__(self, idp: IdentityProvider, sessions: SessionStore, login_states: LoginStateStore,
                 limiter: RateLimiter, login_per_minute: int, policy: LoginPolicy) -> None:
        self._idp, self._sessions, self._login_states = idp, sessions, login_states
        self._limiter, self._login_limit, self._policy = limiter, login_per_minute, policy

    async def begin_login(self, next_path: str | None, client_ip: str, *, register: bool = False,
                          lang: str = "tr") -> LoginStart:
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
            raise AppError("invalid_login_state", 400, "Giriş oturumu geçersiz veya süresi dolmuş; yeniden dene")
        claims = await self._idp.exchange_code(code, login)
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
        return self._idp.logout_url(session.id_token if session else None)

    async def backchannel_logout(self, logout_token: str) -> int:
        """Keycloak'tan gelen arka kanal çıkışı: o Keycloak oturumuna (yoksa kullanıcıya) bağlı oturumlar silinir
        (Z2). Silinen oturum sayısı."""
        claims = await self._idp.verify_logout_token(logout_token)
        if claims.idp_session_id:
            revoked = await self._sessions.revoke(idp_session_id=claims.idp_session_id)
        else:
            revoked = await self._sessions.revoke(subject=claims.subject)
        for session in revoked:     # iptal kurumun denetim kaydında (Y11)
            await self._policy.on_logout(session, backchannel=True)
        return len(revoked)

    async def _throttle(self, kind: str, client_ip: str) -> None:
        """Giriş başlatma ve geri dönüş ayrı kovalar (Ö6): biri doldu diye diğeri kilitlenmez; IPv6 /64 (Ö6)."""
        if not await self._limiter.hit(f"{kind}:{rate_bucket(client_ip)}", self._login_limit, 60):
            raise AppError("rate_limited", 429, "Çok fazla giriş denemesi; bir dakika sonra tekrar dene")
