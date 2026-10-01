from uuid import UUID

from pydantic import BaseModel

from hisar_core.identity import Role
from portal_api.domain.tenant import TenantStatus


class TenantOut(BaseModel):
    id: UUID
    name: str
    slug: str
    status: TenantStatus


class SignupOut(BaseModel):
    tenant_id: UUID
    slug: str | None
    status: TenantStatus


class MeOut(BaseModel):
    email: str
    email_verified: bool
    tenant: TenantOut | None
    role: Role | None
    signup: SignupOut | None


class TenantMeOut(TenantOut):
    limits: dict[str, int]


class LogoutOut(BaseModel):
    logout_url: str
