"""`users.permissions` ve `users.groups` Keycloak'ın izdüşümü (YT2 K1, TL 2026-11-17): kaynak kurum realm'i; rol,
grup ya da üyelik değişince etkilenen kişilerin satırı Keycloak'tan yeniden yazılır (oturumu olmayan kararlar —
görev sahibi, onaylayıcı — ve grup süzgeci güncel kalsın). Oturumdaki izinler belirteçle en geç 5 dk'da tazelenir
(YT2 K5)."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from hisar_core.permissions import expand
from modules.platform.contract import User
from modules.platform.ports import PlatformUnit, RealmGroups, RealmRoles


class AccessProjection:
    def __init__(self, roles: RealmRoles, groups: RealmGroups) -> None:
        self._roles, self._groups = roles, groups

    async def write(self, uow: PlatformUnit, slug: str, user: User) -> User:
        permissions = await self._roles.effective_permissions(slug, user.subject)
        groups = await self._groups.user_groups(slug, user.subject)
        updated = user if groups == user.groups else await uow.users.update(user.id, user.role, groups)
        await uow.users.set_permissions(user.id, permissions)
        return replace(updated, permissions=expand(permissions))

    async def write_subjects(self, uow: PlatformUnit, slug: str, subjects: Iterable[str]) -> int:
        """Kurumda üyeliği olan kişiler (realm'de olup tabloda olmayan hesaplar atlanır); yazılan kişi sayısı."""
        wanted, written = set(subjects), 0
        for user in await uow.users.list():
            if user.subject in wanted:
                await self.write(uow, slug, user)
                written += 1
        return written
