"""Ayarlar › Gruplar (YT2 K1, K7; YT3 K4): kurum realm'inin grup ağacı, üyeler, gruba kurum rolü, SSO grup eşlemesi.
Kurallar serviste.

Grup adresi yolu (`/settings/groups/departman/finans/members`): yol parametresi `path` türünde; sondaki eylem
segmenti (`members`, `roles`, `sso`) alt grup adında ayrılmıştır (`domain/roles.py` RESERVED_SEGMENTS). Genel silme
ucu en sonda: önce eylemli uçlar eşleşir."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from apps.portal_api.api.platform.schemas import (
    GroupCreateIn,
    GroupOut,
    GroupRolesIn,
    GroupSsoIn,
    GroupSsoOut,
    SsoConditionIO,
    SsoRuleIO,
    UserOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.platform.users import user_out
from apps.portal_api.wiring.platform import get_groups_service
from hisar_core.identity import Principal
from modules.platform.domain.roles import TenantGroup, TenantRole
from modules.platform.domain.sso_groups import GroupSso
from modules.platform.services.groups import GroupsService

router = APIRouter(prefix="/settings/groups")


def group_out(g: TenantGroup) -> GroupOut:
    return GroupOut(name=g.name, parent=g.parent, roles=[TenantRole(r).key for r in g.roles])


@router.get("", response_model=list[GroupOut])
async def list_groups(principal: Principal = Depends(current_principal),
                      svc: GroupsService = Depends(get_groups_service)):
    """Ağacın bütün grupları, yola göre sıralı (üst grup alt gruplarından önce)."""
    return [group_out(g) for g in await svc.list(principal)]


@router.post("", response_model=GroupOut, status_code=201)
async def create_group(body: GroupCreateIn, principal: Principal = Depends(current_principal),
                       svc: GroupsService = Depends(get_groups_service)):
    return group_out(await svc.create(principal, body.name, body.parent))


@router.get("/{name:path}/members", response_model=list[UserOut])
async def members(name: str, principal: Principal = Depends(current_principal),
                  svc: GroupsService = Depends(get_groups_service)):
    return [user_out(u) for u in await svc.members(principal, name)]


@router.put("/{name:path}/members/{user_id}", response_model=UserOut)
async def add_member(name: str, user_id: UUID, principal: Principal = Depends(current_principal),
                     svc: GroupsService = Depends(get_groups_service)):
    return user_out(await svc.add_member(principal, name, user_id))


@router.delete("/{name:path}/members/{user_id}", response_model=UserOut)
async def remove_member(name: str, user_id: UUID, principal: Principal = Depends(current_principal),
                        svc: GroupsService = Depends(get_groups_service)):
    return user_out(await svc.remove_member(principal, name, user_id))


@router.put("/{name:path}/roles", response_model=GroupOut)
async def set_roles(name: str, body: GroupRolesIn, principal: Principal = Depends(current_principal),
                    svc: GroupsService = Depends(get_groups_service)):
    return group_out(await svc.set_roles(principal, name, body.roles))


def sso_out(s: GroupSso) -> GroupSsoOut:
    rules = [SsoRuleIO(conditions=[SsoConditionIO(claim=c.claim, value=c.value) for c in r]) for r in s.rules]
    return GroupSsoOut(available=s.available, claim=s.claim, values=list(s.values), max_values=s.max_values,
                       rules=rules, max_conditions=s.max_conditions)


@router.get("/{name:path}/sso", response_model=GroupSsoOut)
async def get_sso(name: str, principal: Principal = Depends(current_principal),
                  svc: GroupsService = Depends(get_groups_service)):
    """Grubun SSO eşlemesi: kurallardan birine (koşulları VE) uyan kişi SSO girişinde gruba girer, uymayan çıkar."""
    return sso_out(await svc.sso(principal, name))


@router.put("/{name:path}/sso", response_model=GroupSsoOut)
async def set_sso(name: str, body: GroupSsoIn, principal: Principal = Depends(current_principal),
                  svc: GroupsService = Depends(get_groups_service)):
    """`rules` eşlemenin tamamı olur (boş = eşleme yok); `values` yalnızca grup talebi değerlerini değiştirir. Kişinin
    bir sonraki SSO girişinde uygulanır."""
    rules = [[(c.claim, c.value) for c in r.conditions] for r in body.rules] if body.rules is not None else None
    return sso_out(await svc.set_sso(principal, name, rules=rules, values=body.values))


@router.delete("/{name:path}", status_code=204)
async def delete_group(name: str,
                       force: bool = Query(False, description="Üyesi, rolü, alt grubu ya da kaynak kullanımı olan "  # noqa: FBT001 DZ2 taban (ADR-094)
                                                              "grubu da sil (onay; kayıtlardaki yollar temizlenir)"),
                       principal: Principal = Depends(current_principal),
                       svc: GroupsService = Depends(get_groups_service)):
    """Grup alt gruplarıyla birlikte silinir; asistan ve koleksiyonların kademe listelerinden yolu ve alt yolları
    aynı işlemde çıkar. Kaynağın tek kullanır grubuysa 409 `group_sole_access` (silme kaynağı herkese açardı)."""
    await svc.delete(principal, name, force)
    return Response(status_code=204)
