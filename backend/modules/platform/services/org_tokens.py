"""Portal oturumundan kurum belirteci (SG F2, ADR-092): iç servislere giden kullanıcı trafiği bunu taşır.

Kurum realm'inde oturumun yenileme belirteciyle Keycloak'tan taze erişim belirteci, standart belirteç değişimiyle
`hisar-internal` hedef kitleli 5 dakikalık belirteç alınır; süresince oturuma bağlı önbellekte. Keycloak'ın döndürdüğü
yeni yenileme belirteci oturuma yazılır. Oturum düşünce (çıkış, arka kanal çıkışı) önbellek de düşer (depo).
"""
from __future__ import annotations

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
