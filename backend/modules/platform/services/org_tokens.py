"""Portal oturumundan kurum belirteci (SG F2, ADR-092): iç servislere giden kullanıcı trafiği bunu taşır.

Kurum realm'inde oturumun yenileme belirteciyle Keycloak'tan taze erişim belirteci, standart belirteç değişimiyle
`hisar-internal` hedef kitleli 5 dakikalık belirteç alınır; süresince oturuma bağlı önbellekte. Keycloak'ın döndürdüğü
yeni yenileme belirteci oturuma yazılır. Oturum düşünce (çıkış, arka kanal çıkışı) önbellek de düşer (depo).
"""
from __future__ import annotations

import secrets

from hisar_core.errors import AppError
from hisar_core.org_token import AUDIENCE
from modules.platform.domain.session import SessionData
from modules.platform.ports import IdentityProviders, SessionStore

# Taşınan belirteç koşu boyunca geçerli kalsın: koşu sırasında rag ve sandbox aynı belirteçle çağrılır; portal sohbet
# koşusunun üst süresinden (agent_timeout_s, 180 sn) uzun pay → 5 dakikalık belirteç ~100 sn önbellekte kalır
EXPIRY_MARGIN_S = 200


class OrgTokens:
    def __init__(self, sessions: SessionStore, idps: IdentityProviders) -> None:
        self._sessions, self._idps = sessions, idps

    async def for_session(self, session_id: str, session: SessionData) -> str | None:
        """Kurum belirteci; kurum realm'i olmayan oturumda (taşınmamış kurum, geçiş) None."""
        if not session.realm or session.tenant_id is None:
            return None
        if cached := await self._sessions.org_token(session_id):
            return cached
        token, ttl_s, refresh = await self._idps.for_realm(session.realm).org_token(session.refresh_token, AUDIENCE)
        if refresh != session.refresh_token:
            await self._sessions.set_refresh(session_id, refresh)
        await self._sessions.put_org_token(session_id, token, ttl_s - EXPIRY_MARGIN_S)
        return token

    async def renewal(self, session_id: str, session: SessionData, ttl_s: int) -> str | None:
        """Belirteçten uzun süren iş (sesli görüşme; TL 2026-11-19 "biletle taze belirteç") için yenileme yetkisi:
        tek iş için gizli değer; sahibi süre boyunca bu oturumun belirtecini ister. Kurum realm'i yoksa None."""
        if not session.realm or session.tenant_id is None:
            return None
        secret = secrets.token_urlsafe(32)
        await self._sessions.put_renewal(secret, session_id, ttl_s)
        return secret

    async def renew(self, secret: str) -> str:
        """Yenileme yetkisiyle taze belirteç; yetki ya da oturum bitmişse 401 (görüşme kapanır)."""
        session_id = await self._sessions.renewal_session(secret) if secret else None
        session = await self._sessions.get(session_id) if session_id else None
        token = await self.for_session(session_id, session) if session_id and session else None
        if token is None:
            raise AppError("not_authenticated", 401, "Oturum sona erdi")
        return token
