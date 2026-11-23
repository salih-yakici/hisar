import unicodedata
from uuid import UUID

# kurumun Keycloak realm'i `t-<kısa ad>` olur; ikisi de değişmez (YT1, docs/03)
SLUG_PATTERN = r"^[a-z][a-z0-9-]{2,30}$"
COMPANY_NAME_MIN, COMPANY_NAME_MAX = 2, 120


# Altyapı ve marka adları: kayıtla alınamaz (security Z10). Alt alan adı / yol çakışması.
RESERVED_SLUGS = frozenset({
    "admin", "administrator", "api", "app", "auth", "billing", "demo", "docs", "grafana", "help",
    "hisar", "keycloak", "langfuse", "litellm", "login", "mail", "minio", "operator", "platform",
    "portal", "root", "security", "status", "support", "system", "test", "www",
})


def is_reserved_slug(slug: str) -> bool:
    return slug in RESERVED_SLUGS or slug.startswith(("hisar-", "admin-", "sys-"))


def normalize_company_name(raw: str) -> str:
    """NFKC + boşluk sadeleştirme; kontrol/biçim karakterleri reddedilir (CR/LF e-posta
    başlığını bozuyordu, Z10)."""
    name = " ".join(unicodedata.normalize("NFKC", raw).split())
    if any(unicodedata.category(c) in ("Cc", "Cf", "Cs", "Co") for c in name):
        raise ValueError("kontrol karakteri")
    if not COMPANY_NAME_MIN <= len(name) <= COMPANY_NAME_MAX:
        raise ValueError("uzunluk")
    return name


def rejected_slug(slug: str, tenant_id: UUID) -> str:
    """Reddedilen başvurunun kısa adını serbest bırakır (Z10); dizinde iz kalır."""
    return f"{slug}~reddedildi~{str(tenant_id)[:8]}"


