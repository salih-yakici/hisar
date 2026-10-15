from dataclasses import dataclass

from hisar_core.identity import Role
from modules.platform.domain.session import SessionData
from modules.platform.domain.tenant import DirectoryEntry, Tenant
from modules.platform.ports import PlatformScope, TenantDirectory


@dataclass(frozen=True)
class MeView:
    email: str
    email_verified: bool
    tenant: Tenant | None
    role: Role | None
    signup: DirectoryEntry | None


class MeService:
    """`/auth/me`: portalın yönlendirme kararı için tek görünüm (docs/03, docs/10)."""

    def __init__(self, directory: TenantDirectory, scope: PlatformScope) -> None:
        self._directory, self._scope = directory, scope

    async def describe(self, session: SessionData) -> MeView:
        tenant, role, signup = None, None, None
        if session.tenant_id is not None:
            async with self._scope(session.tenant_id) as uow:
                user = await uow.users.get_by_subject(session.subject)
                if user is not None:   # üyeliği kaldırılan kişi kiracı bilgisini görmez (security Z2)
                    tenant, role = await uow.tenants.get(), user.role
        if tenant is None:
            signup = await self._directory.signup_for_subject(session.subject)
        return MeView(session.email, session.email_verified, tenant, role, signup)
