from uuid import UUID

from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.platform.schemas import UserInviteIn, UserOut, UserUpdateIn
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.platform import get_users_service
from hisar_core.identity import Principal
from modules.platform.contract import User
from modules.platform.services.users import UsersService

router = APIRouter(prefix="/users")


def _out(u: User) -> UserOut:
    return UserOut(id=u.id, email=u.email, role=u.role, groups=list(u.groups),
                   permissions=sorted(u.effective_permissions))


@router.get("", response_model=list[UserOut])
async def list_users(principal: Principal = Depends(current_principal), svc: UsersService = Depends(get_users_service)):
    return [_out(u) for u in await svc.list(principal)]


@router.post("", response_model=UserOut, status_code=201)
async def invite(body: UserInviteIn, principal: Principal = Depends(current_principal),
                 svc: UsersService = Depends(get_users_service)):
    return _out(await svc.invite(principal, body.email, body.role, body.groups))


@router.patch("/{user_id}", response_model=UserOut)
async def update(user_id: UUID, body: UserUpdateIn, principal: Principal = Depends(current_principal),
                 svc: UsersService = Depends(get_users_service)):
    return _out(await svc.update(principal, user_id, body.role, body.groups))


@router.delete("/{user_id}", status_code=204)
async def remove(user_id: UUID, principal: Principal = Depends(current_principal),
                 svc: UsersService = Depends(get_users_service)):
    await svc.remove(principal, user_id)
    return Response(status_code=204)
