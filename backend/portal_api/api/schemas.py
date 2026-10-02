from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from hisar_core.identity import Role
from portal_api.domain.tenant import SLUG_PATTERN, TenantStatus


class SignupIn(BaseModel):
    company_name: str = Field(min_length=2, max_length=120)
    slug: str = Field(pattern=SLUG_PATTERN)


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


class UserOut(BaseModel):
    id: UUID
    email: str
    role: Role
    groups: list[str]


class UserInviteIn(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    role: Role = Role.MEMBER
    groups: list[str] = Field(default_factory=list, max_length=20)


class UserUpdateIn(BaseModel):
    role: Role | None = None
    groups: list[str] | None = Field(default=None, max_length=20)


class ApiKeyOut(BaseModel):
    id: str
    name: str
    masked: str
    max_budget: float | None
    rpm_limit: int | None
    spend: float
    status: str
    created_at: datetime | None


class ApiKeyCreatedOut(ApiKeyOut):
    key: str | None          # yalnızca ilk yanıtta; tekrar edilen istekte null
    replayed: bool


class ApiKeyCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=60, pattern=r"^[A-Za-z0-9][A-Za-z0-9 ._-]*$")
    max_budget: float | None = Field(default=None, ge=0, le=1_000_000)
    rpm_limit: int | None = Field(default=None, ge=1, le=100_000)
