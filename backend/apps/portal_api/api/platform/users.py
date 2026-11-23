from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.platform.schemas import (
    GrantOut,
    PermissionAccessOut,
    PermissionSourceOut,
    ResourceAccessOut,
    UserAccessOut,
    UserInviteIn,
    UserOut,
    UserUpdateIn,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.platform import get_roles_service, get_users_service
from hisar_core.identity import Principal
from modules.platform.contract import User
from modules.platform.domain.roles import TenantRole
from modules.platform.services.roles import RolesService
from modules.platform.services.users import UsersService

router = APIRouter(prefix="/users")


def user_out(u: User) -> UserOut:
    return UserOut(id=u.id, email=u.email, role=u.role, groups=list(u.groups),
                   permissions=sorted(u.effective_permissions))


@router.get("", response_model=list[UserOut])
async def list_users(principal: Principal = Depends(current_principal), svc: UsersService = Depends(get_users_service)):
    return [user_out(u) for u in await svc.list(principal)]


@router.post("", response_model=UserOut, status_code=201)
async def invite(body: UserInviteIn, principal: Principal = Depends(current_principal),
                 svc: UsersService = Depends(get_users_service)):
    return user_out(await svc.invite(principal, body.email, body.role, body.groups))


@router.patch("/{user_id}", response_model=UserOut)
async def update(user_id: UUID, body: UserUpdateIn, principal: Principal = Depends(current_principal),
                 svc: UsersService = Depends(get_users_service)):
    return user_out(await svc.update(principal, user_id, body.role, body.groups))


@router.delete("/{user_id}", status_code=204)
async def remove(user_id: UUID, principal: Principal = Depends(current_principal),
                 svc: UsersService = Depends(get_users_service)):
    await svc.remove(principal, user_id)
    return Response(status_code=204)


@router.get("/{user_id}/access", response_model=UserAccessOut)
async def access(user_id: UUID, principal: Principal = Depends(current_principal),
                 svc: RolesService = Depends(get_roles_service)):
    """"Neden yetkili" (YT2): kişinin rolleri, grupları ve her iznin kaynağı (Keycloak'tan)."""
    found = await svc.access(principal, user_id)
    return UserAccessOut(
        roles=[GrantOut(role=g.role, key=TenantRole(g.role).key, group=g.group, default=g.default)
               for g in found.roles],
        groups=list(found.groups),
        permissions=[PermissionAccessOut(name=name, sources=[
            PermissionSourceOut(role=s.grant.role, group=s.grant.group, default=s.grant.default,
                                implied_by=s.implied_by) for s in sources]) for name, sources in found.permissions],
        resources=[ResourceAccessOut(kind=r.kind, id=r.id, name=r.name, level=r.level.name.lower(), via=list(r.via))  # type: ignore[arg-type]
                   for r in found.resources])
