"""Ayarlar › Roller (YT2): izin kataloğu, kurum rolleri, kişiye kurum rolü. Kurallar serviste (RolesService)."""
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from apps.portal_api.api.platform.schemas import (
    AccessEventOut,
    AccessPersonOut,
    PermissionOut,
    RoleAssignmentsOut,
    RoleCreateIn,
    RoleOut,
    RoleUpdateIn,
    UserOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.platform.users import user_out
from apps.portal_api.wiring.platform import get_access_history_service, get_roles_service
from hisar_core.identity import Principal
from modules.platform.domain.roles import TenantRole
from modules.platform.services.access_history import AccessHistoryService
from modules.platform.services.roles import RolesService

router = APIRouter(prefix="/settings")


def role_out(r: TenantRole) -> RoleOut:
    return RoleOut(key=r.key, name=r.name, display_name=r.display_name, description=r.description, system=r.system,
                   permissions=sorted(r.permissions))


@router.get("/permissions", response_model=list[PermissionOut])
async def permissions(principal: Principal = Depends(current_principal),
                      svc: RolesService = Depends(get_roles_service)):
    return [PermissionOut(name=p.name, module=p.module, description=p.description, system_roles=list(p.system_roles))
            for p in await svc.catalog(principal)]


@router.get("/access-history", response_model=list[AccessEventOut])
async def access_history(user: UUID | None = None, role: str | None = None, group: str | None = None,
                         since: datetime | None = None,
                         before: int | None = Query(None, description="İmleç: son görülen satırın id'si"),
                         limit: int = Query(50, ge=1, le=100), principal: Principal = Depends(current_principal),
                         svc: AccessHistoryService = Depends(get_access_history_service)):
    """Erişim geçmişi (EG): rol ve yetki olayları, yeniden eskiye."""
    found = await svc.list(principal, user=user, role=role, group=group, since=since, before=before, limit=limit)

    def person(i: UUID | None) -> AccessPersonOut | None:
        return AccessPersonOut(id=i, email=found.emails.get(i)) if i else None
    return [AccessEventOut(id=e.id, at=e.at, action=e.action, cause=e.cause, actor=person(e.actor_id),
                           target=person(e.target_id), via=e.via, permissions_added=list(e.permissions_added),
                           permissions_removed=list(e.permissions_removed), groups_added=list(e.groups_added),
                           groups_removed=list(e.groups_removed), roles_added=list(e.roles_added),
                           roles_removed=list(e.roles_removed), role=e.role, from_role=e.from_role)
            for e in found.events]


@router.get("/roles", response_model=list[RoleOut])
async def list_roles(principal: Principal = Depends(current_principal),
                     svc: RolesService = Depends(get_roles_service)):
    return [role_out(r) for r in await svc.list(principal)]


@router.post("/roles", response_model=RoleOut, status_code=201)
async def create_role(body: RoleCreateIn, principal: Principal = Depends(current_principal),
                      svc: RolesService = Depends(get_roles_service)):
    return role_out(await svc.create(principal, body.key, body.display_name, body.description, body.permissions))


@router.put("/roles/{key}", response_model=RoleOut)
async def update_role(key: str, body: RoleUpdateIn, principal: Principal = Depends(current_principal),
                      svc: RolesService = Depends(get_roles_service)):
    return role_out(await svc.update(principal, key, body.display_name, body.description, body.permissions))


@router.delete("/roles/{key}", status_code=204)
async def delete_role(key: str, force: bool = Query(False, description="Kullanılan rolü de sil (K8 onayı)"),  # noqa: FBT001 DZ2 taban (ADR-094)
                      principal: Principal = Depends(current_principal),
                      svc: RolesService = Depends(get_roles_service)):
    await svc.delete(principal, key, force)
    return Response(status_code=204)


@router.get("/roles/{key}/assignments", response_model=RoleAssignmentsOut)
async def assignments(key: str, principal: Principal = Depends(current_principal),
                      svc: RolesService = Depends(get_roles_service)):
    found = await svc.assignments(principal, key)
    return RoleAssignmentsOut(users=[user_out(u) for u in found.users], groups=list(found.groups))


@router.put("/roles/{key}/users/{user_id}", response_model=UserOut)
async def grant(key: str, user_id: UUID, principal: Principal = Depends(current_principal),
                svc: RolesService = Depends(get_roles_service)):
    return user_out(await svc.grant(principal, key, user_id))


@router.delete("/roles/{key}/users/{user_id}", response_model=UserOut)
async def revoke(key: str, user_id: UUID, principal: Principal = Depends(current_principal),
                 svc: RolesService = Depends(get_roles_service)):
    return user_out(await svc.revoke(principal, key, user_id))
