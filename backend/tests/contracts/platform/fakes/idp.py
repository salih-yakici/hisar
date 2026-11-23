"""platform sözleşme sahtesi: `FakeIdP` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

import secrets
from dataclasses import replace
from typing import TYPE_CHECKING

from hisar_core.errors import AppError
from hisar_core.org_token import realm_of_slug
from modules.platform.domain.login import IdentityClaims, LoginState, LogoutClaims, SessionToken

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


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
        return f"https://idp.test/auth?state={login.oidc_state}&register={register}"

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


def claims(subject: str, verified: bool = True, sid: str | None = None) -> IdentityClaims:
    return IdentityClaims(subject, f"{subject}@test", verified,
                          idp_session_id=sid or f"sid-{subject}", id_token=f"idtok-{subject}")
