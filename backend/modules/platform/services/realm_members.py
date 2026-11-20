"""Kurum realm'indeki üyeler için operatör işleri (YT1, ADR-092): rol / izin izdüşümünün uzlaştırması
(`kc-sync-realms`) ve parola belirleme e-postasının yeniden gönderilmesi (`kc-setup-email`)."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.permissions import expand
from modules.platform.ports import PlatformScope, TenantRealms


class SetupEmails:
    """Parola belirleme e-postasını yeniden gönderir (ilk gönderim düştüyse, kullanıcı "gelmedi" derse;
    TL 2026-11-19)."""

    def __init__(self, scope: PlatformScope, realms: TenantRealms) -> None:
        self._scope, self._realms = scope, realms

    async def resend(self, tenant_id: UUID, email: str) -> None:
        """Üye kurumda ve kurum realm'inde olmalı; değilse 404."""
        async with self._scope(tenant_id) as uow:
            tenant = await uow.tenants.get()
            users = await uow.users.list()
        user = next((u for u in users if (u.email or "").lower() == email.strip().lower()), None)
        if user is None or not await self._realms.has_user(tenant.slug, user.subject):
            raise AppError("not_found", 404, "Üye kurum realm'inde bulunamadı")
        await self._realms.send_setup_email(tenant.slug, user.subject)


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
                    await uow.users.set_permissions(user.id, permissions)
                    changes.append(f"izin: +{len(permissions - before)} -{len(before - permissions)}")
        return changes
