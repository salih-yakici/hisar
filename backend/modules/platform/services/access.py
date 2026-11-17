from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal
from modules.platform.contract import TenantStatus
from modules.platform.domain.session import SessionData
from modules.platform.ports import PlatformScope


class AccessService:
    """Oturum → Principal. Kiracı uçlarının tek giriş kontrolü."""

    def __init__(self, scope: PlatformScope) -> None:
        self._scope = scope

    async def principal(self, session: SessionData) -> Principal:
        if session.tenant_id is None:
            raise AppError("no_tenant", 403, "Hesabın henüz bir kuruma bağlı değil")
        async with self._scope(session.tenant_id) as uow:
            tenant = await uow.tenants.get()
            if tenant is None or tenant.status is not TenantStatus.ACTIVE:
                raise AppError("tenant_not_active", 403, "Kurum hesabı etkin değil")
            user = await uow.users.get_by_subject(session.subject)
        if user is None:
            raise AppError("not_authenticated", 401, "Oturum geçersiz; yeniden giriş yap")
        return Principal(
            tenant_id=session.tenant_id,
            actor=Actor.USER,
            subject=session.subject,
            role=user.role,
            groups=user.groups,
            # Kurum realm'iyle girişte izinler Keycloak'tan (belirteç; ANAYASA §7.18), yoksa rolden (geçiş)
            permissions=frozenset(session.permissions) if session.realm else None,
        )
