"""Portal oturumundan kurum belirteci ve güncel izinler (SG F2, ADR-092; §10).

Kurum realm'inde oturumun yenileme belirteciyle Keycloak'tan taze erişim belirteci alınır: iç servislere kurum belirteci
olarak gider (hedef kitle `hisar-internal`, 5 dk) ve içindeki izinler oturuma yazılır. Portal izin kararını oturumdan
verdiğinden izinler en geç `PERMISSIONS_MAX_AGE_S`'de bir tazelenir: Keycloak'taki rol / grup değişikliği ve Keycloak
oturumunun kapanması o süre içinde portala yansır. Keycloak'a ulaşılamıyorsa (kesinti) oturumdaki izinler
`grace_s` kadar daha geçerli sayılır (TL 2026-11-19; kısıt `identity_outage_grace_s`, 0 = ek süre yok); bitmiş
Keycloak oturumu (401) ek süre almaz. Kurum belirteci ek süre almaz: yeni belirteç Keycloak'sız basılamaz.
Belirteç süresince oturuma bağlı önbellekte; oturum düşünce önbellek de düşer (depo).
"""
from __future__ import annotations

import secrets
import time
from dataclasses import replace

import jwt

from hisar_core.errors import AppError
from modules.platform.domain.session import SessionData
from modules.platform.ports import IdentityProviders, SessionStore

# Taşınan belirteç koşu boyunca geçerli kalsın: koşu sırasında rag aynı belirteçle çağrılır; portal sohbet koşusunun üst
# süresinden (agent_timeout_s, 180 sn) uzun pay → 5 dakikalık belirteç ~100 sn önbellekte kalır
EXPIRY_MARGIN_S = 200
PERMISSIONS_MAX_AGE_S = 300      # K7: Keycloak'taki değişiklik en geç belirteç ömründe geçerli
UNAVAILABLE = "identity_unavailable"


class OrgTokens:
    def __init__(self, sessions: SessionStore, idps: IdentityProviders, grace_s: int = 0, clock=time.time) -> None:
        self._sessions, self._idps, self._grace, self._clock = sessions, idps, grace_s, clock

    async def current(self, session_id: str, session: SessionData) -> SessionData:
        """İzinleri güncel oturum: kurum realm'inde izinler eskiyse Keycloak'tan tazelenir (bitmiş oturum 401)."""
        age = self._clock() - session.permissions_at
        if not _tenant_realm(session) or age < PERMISSIONS_MAX_AGE_S:
            return session
        try:
            return (await self._refresh(session_id, session))[0]
        except AppError as exc:
            if exc.code == UNAVAILABLE and age < PERMISSIONS_MAX_AGE_S + self._grace:
                return session            # Keycloak kesintisi: son bilinen izinler ek süre boyunca
            raise

    async def for_session(self, session_id: str, session: SessionData) -> str | None:
        """Kurum belirteci; kurum realm'i olmayan oturumda (taşınmamış kurum, geçiş) None."""
        if not _tenant_realm(session):
            return None
        if cached := await self._sessions.org_token(session_id):
            return cached
        return (await self._refresh(session_id, session))[1]

    async def _refresh(self, session_id: str, session: SessionData) -> tuple[SessionData, str]:
        got = await self._idps.for_realm(session.realm).session_token(session.refresh_token)
        fresh = replace(session, refresh_token=got.refresh_token, permissions=got.permissions,
                        permissions_at=self._clock())
        await self._sessions.refreshed(session_id, fresh)
        await self._sessions.put_org_token(session_id, got.access_token, got.ttl_s - EXPIRY_MARGIN_S)
        return fresh, got.access_token

    async def renewal(self, session_id: str, session: SessionData, ttl_s: int) -> str | None:
        """Belirteçten uzun süren iş (sesli görüşme; TL 2026-11-19 "biletle taze belirteç") için yenileme yetkisi:
        tek iş için gizli değer; sahibi süre boyunca bu oturumun belirtecini ister. Kurum realm'i ya da şifreleme
        yoksa None (yetki saklanamaz; görüşme belirteçsiz başlamaz)."""
        if not _tenant_realm(session):
            return None
        secret = secrets.token_urlsafe(32)
        return secret if await self._sessions.put_renewal(secret, session_id, ttl_s) else None

    async def renew(self, secret: str) -> tuple[str, int]:
        """Yenileme yetkisiyle taze belirteç ve kalan ömrü (sn); yetki ya da oturum bitmişse 401 (görüşme kapanır)."""
        session_id = await self._sessions.renewal_session(secret) if secret else None
        session = await self._sessions.get(session_id) if session_id else None
        token = await self.for_session(session_id, session) if session_id and session else None
        if token is None:
            raise AppError("not_authenticated", 401, "Oturum sona erdi")
        exp = jwt.decode(token, options={"verify_signature": False}).get("exp", 0)   # kendi aldığımız belirteç
        return token, max(0, int(exp - self._clock()))


def _tenant_realm(session: SessionData) -> bool:
    return bool(session.realm) and session.tenant_id is not None
