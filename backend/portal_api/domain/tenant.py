import re
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from hisar_core.identity import Role


# Keycloak organizasyon kısa adı olur; ikisi de değişmez (ADR-013, docs/03)
SLUG_PATTERN = r"^[a-z][a-z0-9-]{2,30}$"


def is_valid_slug(slug: str) -> bool:
    return re.fullmatch(SLUG_PATTERN, slug) is not None


class TenantStatus(StrEnum):
    PENDING_APPROVAL = "pending_approval"
    PROVISIONING = "provisioning"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REJECTED = "rejected"


@dataclass(frozen=True)
class DirectoryEntry:
    """Kiracılar arası dizinden dönen tek kayıt (ADR-014): yalnızca id, kısa ad, durum."""

    tenant_id: UUID
    slug: str | None
    status: TenantStatus


@dataclass(frozen=True)
class Tenant:
    id: UUID
    name: str
    slug: str
    status: TenantStatus


@dataclass(frozen=True)
class User:
    id: UUID
    tenant_id: UUID
    subject: str
    email: str
    role: Role
    groups: tuple[str, ...]
