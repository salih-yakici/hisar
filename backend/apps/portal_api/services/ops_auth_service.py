"""Operatör konsolu girişi (ADR-029, Y2): hisar-ops realm'i, parola + OTP her girişte (prompt=login).

Müşteri girişiyle aynı korumalar (giriş CSRF'i: tarayıcı bağlama çerezi, tek kullanımlık state, nonce, PKCE);
ek olarak token'da platform-operator rolü ve ikinci etken (amr) şart.
"""
import hmac

from apps.portal_api.domain.client_ip import rate_bucket
from apps.portal_api.domain.login import LoginState
from apps.portal_api.domain.operator import require_operator
from apps.portal_api.domain.session import SessionData
from apps.portal_api.ports import IdentityProvider, LoginStateStore, RateLimiter, SessionStore
from apps.portal_api.services.auth_service import LoginStart
from hisar_core.errors import AppError


class OpsAuthService:
    def __init__(self, idp: IdentityProvider, sessions: SessionStore, login_states: LoginStateStore,
                 limiter: RateLimiter, login_per_minute: int) -> None:
        self._idp, self._sessions, self._login_states = idp, sessions, login_states
        self._limiter, self._login_limit = limiter, login_per_minute

    async def begin_login(self, next_path: str | None, client_ip: str) -> LoginStart:
        await self._throttle("login", client_ip)
        login = LoginState.new(next_path)
        await self._login_states.put(login)
        return LoginStart(self._idp.authorization_url(login, register=False), login.state)

    async def complete_login(self, code: str, state: str, browser_binding: str | None,
                             client_ip: str) -> tuple[str, str]:
        await self._throttle("callback", client_ip)
        if not browser_binding or not hmac.compare_digest(browser_binding, state):
            raise AppError("invalid_login_state", 400, "Giriş bu tarayıcıda başlatılmadı; yeniden dene")
        login = await self._login_states.pop(state)
        if login is None:
            raise AppError("invalid_login_state", 400, "Giriş süresi doldu; yeniden dene")
        claims = await self._idp.exchange_code(code, login)
        require_operator(claims)
        sid = await self._sessions.create(SessionData(claims.subject, claims.email, True, None,
                                                      claims.idp_session_id, claims.id_token))
        return sid, login.next_path

    async def session(self, session_id: str | None) -> SessionData:
        data = await self._sessions.get(session_id) if session_id else None
        if data is None:
            raise AppError("not_authenticated", 401, "Operatör girişi gerekiyor")
        return data

    async def logout(self, session_id: str | None) -> str:
        data = await self._sessions.get(session_id) if session_id else None
        if session_id:
            await self._sessions.delete(session_id)
        return self._idp.logout_url(data.id_token if data else None)

    async def _throttle(self, kind: str, client_ip: str) -> None:
        """Giriş başlatma ve geri dönüş ayrı kovalar (Ö6): biri doldu diye diğeri kilitlenmez; IPv6 /64 (Ö6)."""
        if not await self._limiter.hit(f"{kind}:{rate_bucket(client_ip)}", self._login_limit, 60):
            raise AppError("rate_limited", 429, "Çok fazla giriş denemesi; biraz bekle")
