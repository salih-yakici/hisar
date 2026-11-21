"""Giriş politikaları (ADR-013, ADR-015, ADR-029, ADR-034): doğrulanmış kimliğe kimin, hangi oturumla gireceği.

- `TenantMembership` (portal): kurum oturumu yalnızca kurum realm'inden (YT1, ADR-092); üyelik `users` tablosundan,
  realm'in kurum iddiasıyla uyuşmalı. Kurum SSO'su ile gelen kişi kurumuna bağlanır (ilk girişte üye olarak
  oluşturulur; grupları Keycloak'ın IdP eşleyicisi girişte yazar, YT2 K7). Başvuru realm'i (`hisar`) yalnızca
  başvuru içindir: kurumsuz oturum. Giriş ve çıkış denetim kaydına yazılır.
- `OperatorOnly` (operatör konsolu): token'da konsol rolü (platform-operator ya da catalog-editor) ve ikinci etken
  (amr) şart; kiracısız oturum, konsol rolleri oturumda.
"""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.platform.domain.access_history import AccessCause
from modules.platform.domain.login import IdentityClaims
from modules.platform.domain.operator import require_operator
from modules.platform.domain.session import SessionData
from modules.platform.domain.sso import email_domain, slug_of_alias
from modules.platform.ports import PlatformScope, TenantDirectory
from modules.platform.services.access_projection import record_access


class TenantMembership:
    unauthenticated = "Giriş gerekiyor"

    def __init__(self, directory: TenantDirectory, scope: PlatformScope) -> None:
        self._directory, self._scope = directory, scope

    async def open_session(self, claims: IdentityClaims, client_ip: str) -> SessionData:
        tenant_id = await self._resolve_tenant(claims) if claims.realm else None    # başvuru realm'i: kurum yok
        if tenant_id is not None and str(tenant_id) != (claims.tenant_id or ""):
            tenant_id = None     # kurum realm'inin iddiası üyelikle uyuşmuyor: hiçbir kuruma bağlanmaz (YT1)
        if tenant_id is not None:
            async with self._scope(tenant_id) as uow:
                # Belirteçteki etkin izinler ve gruplar izdüşüme (oturumu olmayan kararlar, grup süzgeci; YT2 K1).
                # Kurum SSO'suyla gelende de: SSO grup eşlemesini Keycloak'ın IdP eşleyicisi belirteçten önce uygular
                before = await uow.users.get_by_subject(claims.subject)
                if before is not None:      # EG: belirteçteki fark (SSO eşleyicisi, Keycloak'ta elle değişiklik)
                    await record_access(uow, before, before.groups if claims.groups is None else claims.groups,
                                        claims.permissions, AccessCause(
                                            "sso_login" if claims.idp_alias else "login", claims.subject, before.id))
                user = await uow.users.touch_login(claims.subject, claims.email, frozenset(claims.permissions),
                                                   claims.groups)
                if user is None:
                    tenant_id = None   # izdüşüm ile tablo ayrışmışsa güvenli taraf: kiracısız
                else:
                    await uow.audit.append("auth.login", resource=str(user.id), actor_type="user",
                                           user_id=user.id, detail={"ip": client_ip})
        return SessionData(claims.subject, claims.email, claims.email_verified, tenant_id,
                           idp_session_id=claims.idp_session_id, id_token=claims.id_token, realm=claims.realm,
                           permissions=claims.permissions if tenant_id else (),
                           refresh_token=claims.refresh_token if tenant_id else "")

    async def on_logout(self, session: SessionData, *, backchannel: bool = False) -> None:
        if not session.tenant_id:
            return
        async with self._scope(session.tenant_id) as uow:
            user = await uow.users.get_by_subject(session.subject)
            if user:
                await uow.audit.append("auth.logout", resource=str(user.id), actor_type="user", user_id=user.id,
                                       detail={"via": "backchannel"} if backchannel else None)

    async def _resolve_tenant(self, claims: IdentityClaims) -> UUID | None:
        """Üyelik users tablosundan (ADR-015). Askıdaki kiracı da bağlanır; erişim kararı (tenant_not_active)
        istekte verilir.

        Kurum SSO'su (ADR-034): giriş kurumun kendi sağlayıcısından geldiyse (Keycloak'ın `identity_provider`
        notu) kişi o kuruma bağlanır — ilk girişte üye olarak oluşturulur; grupları belirteçten (open_session)."""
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
            user = await uow.users.get_by_subject(claims.subject)
            if user is None:
                limits = await uow.effective_limits()
                if len(await uow.users.list()) >= limits[Limit.USERS_PER_TENANT]:
                    await uow.audit.append("auth.sso_refused", actor_type="system", detail={"reason": "user_limit"})
                    return None
                try:
                    user = await uow.users.create(claims.subject, claims.email, Role.MEMBER, ())
                except AppError:
                    return None    # e-posta başka bir hesapla kurumda ya da başka kurumda üye
                await uow.audit.append("user.sso_joined", resource=str(user.id), actor_type="system",
                                       user_id=user.id, detail={"groups": list(claims.groups or ())})
        return tenant_id


class OperatorOnly:
    unauthenticated = "Operatör girişi gerekiyor"

    async def open_session(self, claims: IdentityClaims, client_ip: str) -> SessionData:
        roles = require_operator(claims)
        return SessionData(claims.subject, claims.email, True, None, claims.idp_session_id, claims.id_token,
                           roles=roles)

    async def on_logout(self, session: SessionData, *, backchannel: bool = False) -> None:
        return None
