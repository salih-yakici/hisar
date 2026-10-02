import re
import unicodedata
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from hisar_core.identity import Role


# Keycloak organizasyon kısa adı olur; ikisi de değişmez (ADR-013, docs/03)
SLUG_PATTERN = r"^[a-z][a-z0-9-]{2,30}$"


# Altyapı ve marka adları: kayıtla alınamaz (security Z10). Alt alan adı / yol çakışması.
RESERVED_SLUGS = frozenset({
    "admin", "administrator", "api", "app", "auth", "billing", "demo", "docs", "grafana", "help",
    "hisar", "keycloak", "langfuse", "litellm", "login", "mail", "minio", "operator", "platform",
    "portal", "root", "security", "status", "support", "system", "test", "www",
})


def is_valid_slug(slug: str) -> bool:
    return re.fullmatch(SLUG_PATTERN, slug) is not None


def is_reserved_slug(slug: str) -> bool:
    return slug in RESERVED_SLUGS or slug.startswith(("hisar-", "admin-", "sys-"))


def normalize_company_name(raw: str) -> str:
    """NFKC + boşluk sadeleştirme; kontrol/biçim karakterleri reddedilir (CR/LF e-posta
    başlığını bozuyordu, Z10)."""
    name = " ".join(unicodedata.normalize("NFKC", raw).split())
    if any(unicodedata.category(c) in ("Cc", "Cf", "Cs", "Co") for c in name):
        raise ValueError("kontrol karakteri")
    if not 2 <= len(name) <= 120:
        raise ValueError("uzunluk")
    return name


def rejected_slug(slug: str, tenant_id) -> str:
    """Reddedilen başvurunun kısa adını serbest bırakır (Z10); dizinde iz kalır."""
    return f"{slug}~reddedildi~{str(tenant_id)[:8]}"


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
