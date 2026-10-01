from dataclasses import dataclass

from hisar_core.identity import Role
from portal_api.domain.session import SessionData
from portal_api.domain.tenant import DirectoryEntry, Tenant
from portal_api.ports import TenantDirectory, TenantScope


@dataclass(frozen=True)
class MeView:
    email: str
    email_verified: bool
    tenant: Tenant | None
    role: Role | None
    signup: DirectoryEntry | None


class MeService:
    """`/auth/me`: portalın yönlendirme kararı için tek görünüm (docs/03, docs/10)."""

    def __init__(self, directory: TenantDirectory, scope: TenantScope) -> None:
        self._directory, self._scope = directory, scope

    async def describe(self, session: SessionData) -> MeView:
        tenant, role, signup = None, None, None
        if session.tenant_id is not None:
            async with self._scope(session.tenant_id) as uow:
                tenant = await uow.tenants.get()
                user = await uow.users.get_by_subject(session.subject)
                role = user.role if user else None
        else:
            signup = await self._directory.pending_for_subject(session.subject)
        return MeView(session.email, session.email_verified, tenant, role, signup)
