"""Var olan kurumların kurum realm'ine taşınması (YT1 §6, ADR-092; TL 2026-11-17: "kimliği koru", "parola
belirleme e-postası").

Her üye için: hesap başvuru realm'inden (`hisar`) okunur, yedek çağırana verilir, oradan silinir ve **aynı kimlikle**
(`sub`) kurum realm'ine içeri alınır — kişi kimliğini tutan hiçbir tablo değişmez. Sistem rolü veritabanındaki rolden
(`rol:<rol>`); parola özeti taşınmaz, federe (SSO) bağlantısı yoksa parola belirleme e-postası gider. E-posta
gönderilemezse (SMTP) taşıma durmaz: hesap taşınmış kalır, rapor kimlere gitmediğini söyler; sonra
`resend_setup_email` (TL 2026-11-19). Yeniden uygulanabilir: kurum realm'inde zaten olan hesap atlanır. Silmeden
önce yedek dışarı yazılır; geri alma `restore`.
"""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.permissions import expand
from modules.platform.domain.sso import idp_alias
from modules.platform.ports import LegacyIdentityUsers, PlatformScope, TenantRealms

log = logging.getLogger(__name__)
_KEEP = ("id", "username", "email", "emailVerified", "enabled", "firstName", "lastName", "attributes",
         "createdTimestamp")


@dataclass
class MigrationReport:
    slug: str
    moved: int = 0
    already: int = 0
    missing: list[str] = field(default_factory=list)      # kayıtta olup başvuru realm'inde bulunmayan (kimlik)
    setup_emails: int = 0
    email_failed: list[str] = field(default_factory=list)  # parola e-postası gönderilemeyen (adres; taşıma tamam)
    sso_reapproval: bool = False      # canlı SSO başvuru realm'inde: kurum bilgileri yeniden gönderip onaylatmalı


def portable(rep: dict, providers: set[str]) -> dict:
    """Kurum realm'ine taşınacak temsil: kimlik ve profil; parola, roller, gruplar taşınmaz. Federe bağlantı yalnızca
    sağlayıcı hedef realm'de varsa."""
    out = {k: rep[k] for k in _KEEP if k in rep}
    links = [{k: f[k] for k in ("identityProvider", "userId", "userName") if k in f}
             for f in rep.get("federatedIdentities") or [] if f.get("identityProvider") in providers]
    if links:
        out["federatedIdentities"] = links
    out["requiredActions"] = []
    return out


class RealmMigration:
    def __init__(self, scope: PlatformScope, realms: TenantRealms, legacy: LegacyIdentityUsers) -> None:
        self._scope, self._realms, self._legacy = scope, realms, legacy

    async def migrate(self, tenant_id: UUID, backup: Callable[[dict], Awaitable[None] | None]) -> MigrationReport:
        """`backup(temsil)` hesap silinmeden ÖNCE çağrılır (yedek dosyası)."""
        async with self._scope(tenant_id) as uow:
            tenant = await uow.tenants.get()
            users = await uow.users.list()
            sso = await uow.sso.get()
        await self._realms.ensure(tenant.slug, tenant_id, tenant.name or tenant.slug)
        providers = await self._realms.identity_providers(tenant.slug)
        report = MigrationReport(tenant.slug)
        # OIDC istemci sırrı uygulandıktan sonra saklanmaz (ADR-034): sağlayıcı realm'e kopyalanamaz, yeniden onay
        report.sso_reapproval = bool(sso and sso.live and idp_alias(tenant.slug) not in providers)
        for user in users:
            if await self._realms.has_user(tenant.slug, user.subject):
                report.already += 1
                await self._realms.set_role(tenant.slug, user.subject, user.role.value)
                continue
            rep = await self._legacy.export_user(user.subject)
            if rep is None:
                report.missing.append(user.subject)
                continue
            result = backup({"tenant": tenant.slug, "user": rep})
            if result is not None:
                await result
            await self._legacy.delete_user(user.subject)
            target = portable(rep, providers)
            await self._realms.import_user(tenant.slug, target)
            await self._realms.set_role(tenant.slug, user.subject, user.role.value)
            report.moved += 1
            if not target.get("federatedIdentities"):
                try:
                    await self._realms.send_setup_email(tenant.slug, user.subject)
                    report.setup_emails += 1
                except AppError as exc:
                    log.warning("realm_migration.setup_email_failed", extra={"tenant": tenant.slug, "code": exc.code})
                    report.email_failed.append(user.email)
        return report

    async def resend_setup_email(self, tenant_id: UUID, email: str) -> None:
        """Parola belirleme e-postasını yeniden gönder (taşımada gitmediyse, kullanıcı "gelmedi" derse). Üye kurum
        realm'inde olmalı; değilse 404 (önce taşıma)."""
        async with self._scope(tenant_id) as uow:
            tenant = await uow.tenants.get()
            users = await uow.users.list()
        user = next((u for u in users if (u.email or "").lower() == email.strip().lower()), None)
        if user is None or not await self._realms.has_user(tenant.slug, user.subject):
            raise AppError("not_found", 404, "Üye kurum realm'inde bulunamadı")
        await self._realms.send_setup_email(tenant.slug, user.subject)

    async def restore(self, entry: dict) -> None:
        """Yedek satırından geri alma: kurum realm'indeki kopya silinir, hesap aynı kimlikle başvuru realm'ine döner."""
        rep = entry["user"]
        if await self._realms.has_user(entry["tenant"], rep["id"]):
            await self._realms.remove(entry["tenant"], rep["id"])
        await self._legacy.restore_user({k: v for k, v in rep.items() if k not in ("access", "notBefore")})


class RoleProjection:
    """`users.role` ve `users.permissions` Keycloak'ın izdüşümü (TL 2026-11-17 / 2026-11-18): kaynak kurum
    realm'indeki roller; alanları giriş ve UsersService yazar (önce Keycloak). Uzlaştırma (kc-sync-realms) farkı
    Keycloak'a göre düzeltir ve raporlar. Keycloak'ta sistem rolü olmayan üye (taşınmamış) dokunulmadan bırakılır."""

    ORDER = (Role.OWNER.value, Role.ADMIN.value, Role.MEMBER.value)      # en yetkiliden

    def __init__(self, scope: PlatformScope, realms: TenantRealms) -> None:
        self._scope, self._realms = scope, realms

    async def reconcile(self, tenant_id: UUID, slug: str) -> list[str]:
        roles = await self._realms.system_roles(slug, self.ORDER)
        changes: list[str] = []
        async with self._scope(tenant_id) as uow:
            for user in await uow.users.list():
                wanted = roles.get(user.subject)
                if wanted is None:
                    continue                    # Keycloak'ta sistem rolü yok (taşınmamış): dokunulmaz
                if wanted != user.role.value:
                    await uow.users.update(user.id, Role(wanted), user.groups)
                    await uow.audit.append("user.role_reconciled", resource=str(user.id), actor_type="system",
                                           detail={"role": wanted, "from_role": user.role.value})
                    changes.append(f"rol: {user.role.value} → {wanted}")
                # Etkin izinler (kurum rolleri, gruplar, katalogdaki yeni izinler); fark sayısı raporlanır, değer yok
                permissions, before = expand(await self._realms.effective_permissions(slug, user.subject)), \
                    user.effective_permissions
                if permissions != before:
                    await uow.users.set_permissions(user.id, permissions)
                    changes.append(f"izin: +{len(permissions - before)} -{len(before - permissions)}")
        return changes

