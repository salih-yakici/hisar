"""Kurum realm'indeki üyeler için operatör işleri (YT1, YT2, ADR-092): grupların ve SSO grup eşlemesinin Keycloak'a
taşınması, grup / rol / izin izdüşümünün uzlaştırması (`kc-sync-realms`), parola belirleme e-postasının yeniden
gönderilmesi (`kc-setup-email`)."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from hisar_core.permissions import expand
from modules.platform.contract import current_tenant
from modules.platform.domain.access_history import AccessCause
from modules.platform.domain.default_roles import DEFAULT_ROLES_MARKER, DEFAULT_ROLES_VERSION, plan_seed
from modules.platform.domain.roles import is_custom_role
from modules.platform.domain.sso_groups import SsoLink
from modules.platform.ports import PlatformScope, RealmGroupSync, SsoIdentityAdmin, TenantRealms
from modules.platform.services.access_projection import record_access


class SetupEmails:
    """Parola belirleme e-postasını yeniden gönderir (ilk gönderim düştüyse, kullanıcı "gelmedi" derse;
    TL 2026-11-19)."""

    def __init__(self, scope: PlatformScope, realms: TenantRealms) -> None:
        self._scope, self._realms = scope, realms

    async def resend(self, tenant_id: UUID, email: str) -> None:
        """Üye kurumda ve kurum realm'inde olmalı; değilse 404."""
        async with self._scope(tenant_id) as uow:
            tenant = await current_tenant(uow.tenants)
            users = await uow.users.list()
        user = next((u for u in users if (u.email or "").lower() == email.strip().lower()), None)
        if user is None or not await self._realms.has_user(tenant.slug, user.subject):
            raise AppError("not_found", 404, "Üye kurum realm'inde bulunamadı")
        await self._realms.send_setup_email(tenant.slug, user.subject)


async def seed_default_roles(scope: PlatformScope, realms: TenantRealms, tenant_id: UUID, slug: str) -> list[str]:
    """Hazır roller (RS): kurum realm'inde bir kez açılır (kurum onayı ve `kc-sync-realms`). Kural burada (denetim
    bulgusu 2): işaret varsa hiçbir şey; aynı adlı kurum rolüne dokunulmaz; kurumun rol ve rol başına izin
    sınırlarına sığmayan açılmaz (bulgu 1). Sıra açılış → denetim kaydı → işaret (bulgu 3): kayıt yazılamazsa
    işaret de yazılmaz, sonraki eşitleme kalanı tamamlar. Kurum sonra değiştirir ya da siler; işaret geri getirmez."""
    if await realms.realm_attribute(slug, DEFAULT_ROLES_MARKER) is not None:
        return []
    async with scope(tenant_id) as uow:
        limits = await uow.effective_limits()
    roles = await realms.list_roles(slug)
    create, skipped = plan_seed((r.name for r in roles), sum(is_custom_role(r.name) for r in roles),
                                limits[Limit.TENANT_ROLES_MAX], limits[Limit.ROLE_PERMISSIONS_MAX])
    for role in create:
        await realms.create_role(slug, role)
    async with scope(tenant_id) as uow:
        await uow.audit.append("tenant.default_roles_seeded", resource=slug, actor_type="system",
                               detail={"roles": [r.name for r in create], "version": DEFAULT_ROLES_VERSION,
                                       "skipped": [{"role": n, "reason": why} for n, why in skipped]})
    await realms.set_realm_attribute(slug, DEFAULT_ROLES_MARKER, DEFAULT_ROLES_VERSION)
    return [f"hazır rol: {r.name}" for r in create] + \
        [f"hazır rol açılmadı ({why}): {n}" for n, why in skipped if why != "exists"]


class DefaultRoles:
    """`kc-sync-realms` için hazır rol açılışı (RS): var olan kurumlarda bir kez."""

    def __init__(self, scope: PlatformScope, realms: TenantRealms) -> None:
        self._scope, self._realms = scope, realms

    async def seed(self, tenant_id: UUID, slug: str) -> list[str]:
        return await seed_default_roles(self._scope, self._realms, tenant_id, slug)


class RoleProjection:
    """`users.role` ve `users.permissions` Keycloak'ın izdüşümü (TL 2026-11-17 / 2026-11-18): kaynak kurum
    realm'indeki roller; alanları giriş ve UsersService yazar (önce Keycloak). Uzlaştırma (kc-sync-realms) farkı
    Keycloak'a göre düzeltir ve raporlar. Keycloak'ta sistem rolü olmayan üye (realm'de hesabı yok) dokunulmadan
    bırakılır."""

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
                    continue                    # Keycloak'ta sistem rolü yok: dokunulmaz
                if wanted != user.role.value:
                    await uow.users.update(user.id, Role(wanted), user.groups)
                    await uow.audit.append("user.role_reconciled", resource=str(user.id), actor_type="system",
                                           detail={"role": wanted, "from_role": user.role.value})
                    changes.append(f"rol: {user.role.value} → {wanted}")
                # Etkin izinler (kurum rolleri, gruplar, katalogdaki yeni izinler); fark sayısı raporlanır, değer yok
                permissions, before = expand(await self._realms.effective_permissions(slug, user.subject)), \
                    user.effective_permissions
                if permissions != before:
                    await record_access(uow, user, user.groups, permissions, AccessCause("reconcile"))
                    await uow.users.set_permissions(user.id, permissions)
                    changes.append(f"izin: +{len(permissions - before)} -{len(before - permissions)}")
        return changes


class GroupProjection:
    """Gruplar Keycloak realm gruplarında (YT2 K1). Taşıma (§5.4): `users.groups`'taki her ad realm'de grup açılır
    (yoksa), üyelik yazılır (eksikse); sonra `users.groups` Keycloak'taki üyeliğin izdüşümü olur. Yalnızca ekler, hiçbir
    grubu ya da üyeliği silmez: yeniden uygulanabilir ve tablo Keycloak'ın alt kümesi kaldıkça değişiklik üretmez (yazma
    yolları önce Keycloak'a yazar). Realm'de hesabı olmayan üye atlanır. Rapor sayı ve grup adı taşır, kişi değil."""

    def __init__(self, scope: PlatformScope, realms: RealmGroupSync) -> None:
        self._scope, self._realms = scope, realms

    async def reconcile(self, tenant_id: UUID, slug: str) -> list[str]:
        changes: list[str] = []
        async with self._scope(tenant_id) as uow:
            users = await uow.users.list()
            existing = {g.name for g in await self._realms.list_groups(slug)}
            for name in sorted({g for u in users for g in u.groups} - existing):
                await self._realms.create_group(slug, name)
                changes.append(f"grup açıldı: {name}")
            joined = projected = 0
            for user in users:
                if not await self._realms.has_user(slug, user.subject):
                    continue
                have = set(await self._realms.user_groups(slug, user.subject))
                for name in sorted(set(user.groups) - have):
                    await self._realms.add_member(slug, name, user.subject)
                    joined += 1
                groups = tuple(sorted(have | set(user.groups)))
                if groups != tuple(sorted(user.groups)):
                    await record_access(uow, user, groups, user.effective_permissions, AccessCause("reconcile"))
                    await uow.users.update(user.id, user.role, groups)
                    projected += 1
            if joined:
                changes.append(f"grup üyeliği: +{joined}")
            if projected:
                changes.append(f"grup izdüşümü: {projected} kişi")
        return changes


class SsoGroupMigration:
    """Geçiş (ANAYASA §15.30, YT2 K7): YT2 öncesi SSO grup eşlemesi uygulamada (`tenant_sso.group_map`) ve sağlayıcının
    grupları `idp_groups` özniteliğine kopyalanıyordu. Canlı SSO'lu kurumda eşleme grup başına Keycloak IdP
    eşleyicisine taşınır, eski eşleyici kalkar, uygulamadaki eşleme boşaltılır. Canlı olmayan kurumun eşlemesi
    taşınamaz (sağlayıcı Keycloak'ta yok): raporlanır, sütun düşene kadar durur. Yeniden uygulanabilir."""

    def __init__(self, scope: PlatformScope, idp: SsoIdentityAdmin) -> None:
        self._scope, self._idp = scope, idp

    async def reconcile(self, tenant_id: UUID, slug: str) -> list[str]:
        async with self._scope(tenant_id) as uow:
            cfg, legacy = await uow.sso.get(), await uow.sso.legacy_group_map()
        if cfg is None:
            return []
        if not cfg.live:
            return [f"SSO grup eşlemesi taşınamadı (SSO canlı değil): {len(legacy)} kural"] if legacy else []
        changes = await self._idp.migrate_group_map(slug, SsoLink(cfg.protocol, cfg.group_claim), legacy)
        if legacy:
            async with self._scope(tenant_id) as uow:
                await uow.sso.clear_legacy_group_map()
                await uow.audit.append("sso.groups_migrated", actor_type="system", detail={"rules": len(legacy)})
        return changes
