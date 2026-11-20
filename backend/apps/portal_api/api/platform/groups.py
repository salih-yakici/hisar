"""Ayarlar › Gruplar (YT2 K1, K7): kurum realm'inin grupları, üyeler, gruba kurum rolü, SSO grup eşlemesi. Kurallar
serviste."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from apps.portal_api.api.platform.schemas import (
    GroupCreateIn,
    GroupOut,
    GroupRolesIn,
    GroupSsoIn,
    GroupSsoOut,
    UserOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.platform.users import user_out
from apps.portal_api.wiring.platform import get_groups_service
from hisar_core.identity import Principal
from modules.platform.domain.roles import TenantGroup, TenantRole
from modules.platform.domain.sso import GroupSso
from modules.platform.services.groups import GroupsService

router = APIRouter(prefix="/settings/groups")


def group_out(g: TenantGroup) -> GroupOut:
    return GroupOut(name=g.name, roles=[TenantRole(r).key for r in g.roles])


@router.get("", response_model=list[GroupOut])
async def list_groups(principal: Principal = Depends(current_principal),
                      svc: GroupsService = Depends(get_groups_service)):
    return [group_out(g) for g in await svc.list(principal)]


@router.post("", response_model=GroupOut, status_code=201)
async def create_group(body: GroupCreateIn, principal: Principal = Depends(current_principal),
                       svc: GroupsService = Depends(get_groups_service)):
    return group_out(await svc.create(principal, body.name))


@router.delete("/{name}", status_code=204)
async def delete_group(name: str, force: bool = Query(False, description="Üyesi / rolü olan grubu da sil (K8 onayı)"),
                       principal: Principal = Depends(current_principal),
                       svc: GroupsService = Depends(get_groups_service)):
    await svc.delete(principal, name, force)
    return Response(status_code=204)


@router.get("/{name}/members", response_model=list[UserOut])
async def members(name: str, principal: Principal = Depends(current_principal),
                  svc: GroupsService = Depends(get_groups_service)):
    return [user_out(u) for u in await svc.members(principal, name)]


@router.put("/{name}/members/{user_id}", response_model=UserOut)
async def add_member(name: str, user_id: UUID, principal: Principal = Depends(current_principal),
                     svc: GroupsService = Depends(get_groups_service)):
    return user_out(await svc.add_member(principal, name, user_id))


@router.delete("/{name}/members/{user_id}", response_model=UserOut)
async def remove_member(name: str, user_id: UUID, principal: Principal = Depends(current_principal),
                        svc: GroupsService = Depends(get_groups_service)):
    return user_out(await svc.remove_member(principal, name, user_id))


@router.put("/{name}/roles", response_model=GroupOut)
async def set_roles(name: str, body: GroupRolesIn, principal: Principal = Depends(current_principal),
                    svc: GroupsService = Depends(get_groups_service)):
    return group_out(await svc.set_roles(principal, name, body.roles))


def sso_out(s: GroupSso) -> GroupSsoOut:
    return GroupSsoOut(available=s.available, claim=s.claim, values=list(s.values), max_values=s.max_values)


@router.get("/{name}/sso", response_model=GroupSsoOut)
async def get_sso(name: str, principal: Principal = Depends(current_principal),
                  svc: GroupsService = Depends(get_groups_service)):
    """Grubun SSO eşlemesi: kurum sağlayıcısının grup talebinde bu değerlerden biri olan kişi girişte gruba girer."""
    return sso_out(await svc.sso(principal, name))


@router.put("/{name}/sso", response_model=GroupSsoOut)
async def set_sso(name: str, body: GroupSsoIn, principal: Principal = Depends(current_principal),
                  svc: GroupsService = Depends(get_groups_service)):
    """Eşleme tam olarak `values` olur (boş = eşleme yok). Kişinin bir sonraki SSO girişinde uygulanır."""
    return sso_out(await svc.set_sso(principal, name, body.values))
