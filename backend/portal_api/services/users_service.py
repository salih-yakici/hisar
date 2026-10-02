from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from portal_api.domain.tenant import User
from portal_api.domain.users import ensure_not_last_owner, normalize_groups, require_can_assign
from portal_api.ports import IdentityUsers, TenantScope


class UsersService:
    """Kiracı üyeleri (ADR-015): üyelik yalnızca davetle, doğruluk kaynağı users tablosu."""

    def __init__(self, scope: TenantScope, identities: IdentityUsers) -> None:
        self._scope, self._identities = scope, identities

    async def list(self, actor: Principal) -> list[User]:
        async with self._scope(actor.tenant_id) as uow:
            return await uow.users.list()

    async def invite(self, actor: Principal, email: str, role: Role, groups: list[str]) -> User:
        require_can_assign(actor, role)
        groups_ = normalize_groups(groups)
        email = email.strip().lower()
        keycloak_id, needs_setup = await self._identities.ensure_user(email)
        async with self._scope(actor.tenant_id) as uow:
            user = await uow.users.create(keycloak_id, email, role, groups_)
            await uow.audit.append("user.invited", resource=str(user.id), actor_type="user",
                                   detail={"by": actor.subject, "role": role.value, "setup_email": needs_setup})
        if needs_setup:   # yeni ya da sıfırlanmış hesap; doğrulanmış var olan hesaba yalnızca üyelik eklenir
            await self._identities.send_setup_email(keycloak_id)
        return user

    async def update(self, actor: Principal, user_id: UUID, role: Role | None, groups: list[str] | None) -> User:
        async with self._scope(actor.tenant_id) as uow:
            user = await self._get(uow, user_id)
            new_role = role or user.role
            require_can_assign(actor, new_role, user.role)
            ensure_not_last_owner(len(await uow.users.with_role(Role.OWNER)), user.role, new_role)
            updated = await uow.users.update(
                user_id, new_role, normalize_groups(groups) if groups is not None else user.groups
            )
            await uow.audit.append("user.updated", resource=str(user_id), actor_type="user",
                                   detail={"by": actor.subject, "role": new_role.value, "groups": list(updated.groups)})
        return updated

    async def remove(self, actor: Principal, user_id: UUID) -> None:
        async with self._scope(actor.tenant_id) as uow:
            user = await self._get(uow, user_id)
            require_can_assign(actor, user.role, user.role)
            ensure_not_last_owner(len(await uow.users.with_role(Role.OWNER)), user.role, None)
            await uow.users.delete(user_id)
            await uow.audit.append("user.removed", resource=str(user_id), actor_type="user",
                                   detail={"by": actor.subject})

    @staticmethod
    async def _get(uow, user_id: UUID) -> User:
        user = await uow.users.get(user_id)
        if user is None:       # başka kiracının kullanıcısı da buraya düşer (RLS): 404, 403 değil
            raise AppError("not_found", 404, "Kullanıcı bulunamadı")
        return user
