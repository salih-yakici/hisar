"""Operatör konsolu kuralları (ADR-029, Y2): kim girebilir, denetim kaydında nasıl görünür."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from hisar_core.errors import AppError
from modules.platform.contract import DayUsage, Metrics, NamedUsage, TenantStatus
from modules.platform.domain.login import IdentityClaims

OPERATOR_ROLE = "platform-operator"
CATALOG_EDITOR_ROLE = "catalog-editor"          # yalnızca şablon kataloğu (SK, ADR-080 / ADR-029 eki)
CONSOLE_ROLES = frozenset({OPERATOR_ROLE, CATALOG_EDITOR_ROLE})
# Keycloak amr değerleri: parola "pwd"; ikinci etken OTP "otp", donanım/yazılım anahtarı "hwk"/"swk"
SECOND_FACTORS = frozenset({"otp", "hwk", "swk", "mfa"})


def require_operator(claims: IdentityClaims) -> tuple[str, ...]:
    """Rol hisar-ops realm'inde verilir (müşteri realm'inde yok); ikinci etkensiz giriş konsola giremez. Döner:
    konsol rolleri (oturuma yazılır; rol değişikliği sonraki girişte geçerli)."""
    roles = tuple(sorted(CONSOLE_ROLES.intersection(claims.roles)))
    if not roles:
        raise AppError("operator_required", 403, "Bu hesap operatör değil")
    if not SECOND_FACTORS.intersection(claims.amr):
        raise AppError("mfa_required", 403, "Operatör girişi iki aşamalı doğrulama ister")
    return roles


def require_console_role(roles: tuple[str, ...], *allowed: str) -> None:
    """Uç başına rol: kurum, kısıt, fiyat, araçlar yalnızca platform-operator; katalog editörü yalnızca katalog."""
    if not set(allowed).intersection(roles):
        raise AppError("operator_role_required", 403, "Bu işlem için operatör rolün yetmiyor")


def operator_actor(email: str, subject: str) -> str:
    """Denetim kaydında operatör: kişiye bağlı (CLI'daki işletim sistemi kullanıcısından güçlü, Z12)."""
    return f"ops:{email or subject}"


@dataclass(frozen=True)
class TenantSummary:
    """Konsoldaki kurum satırı: dizin + SAYILAR + kullanım toplamı. Müşteri içeriği (doküman adı, metin,
    kullanıcı e-postası) yok; başvuranın yalnızca alan adı."""

    tenant_id: UUID
    slug: str
    name: str
    status: TenantStatus
    requester_domain: str | None
    created_at: datetime
    users: int = 0
    collections: int = 0
    documents: int = 0
    assistants: int = 0
    last_activity: datetime | None = None
    usage: Metrics = Metrics()              # son 30 gün, LİSTE fiyatıyla (LiteLLM)
    price_factor: float = 1.0               # kurum fiyatı = liste × çarpan (ADR-030)
    monthly_budget: float | None = None     # kurumun ödediği birimde

    @property
    def customer_spend(self) -> float:
        """Son 30 gün, kurumun ödediği fiyatla."""
        return round(self.usage.spend * self.price_factor, 6)


@dataclass(frozen=True)
class TenantDetail:
    summary: TenantSummary
    daily: list[DayUsage]                   # kurum fiyatıyla (müşterinin gördüğüyle aynı)
    by_model: list[NamedUsage]
    month_spend: float = 0.0                # bu takvim ayı, kurum fiyatıyla (aylık bütçenin dönemi)


@dataclass(frozen=True)
class OpsTool:
    key: str
    name: str
    description: str
    url: str


# Sıra = konsoldaki sıra. Açıklamalar çeviri anahtarı (ön yüz t() ile çevirir).
TOOLS = (
    ("grafana", "Grafana", "Panolar, loglar, alarmlar — sistem ve kurum ayrıntısı"),
    ("litellm", "LiteLLM", "Model geçidi: takımlar, anahtarlar, harcama kayıtları"),
    ("langfuse", "Langfuse", "Model çağrısı izleri (içerik yok, ADR-005)"),
    ("keycloak", "Keycloak", "Kimlik yönetimi (her işlem alarm üretir)"),
    ("prometheus", "Prometheus", "Ham metrikler ve hedef durumu"),
    ("alertmanager", "Alertmanager", "Etkin alarmlar ve susturmalar"),
    ("mailpit", "Mailpit", "Yerel e-posta kutusu (yalnızca geliştirme)"),
)


def ops_tools(urls: dict[str, str]) -> list[OpsTool]:
    """Yapılandırmada adresi olan araçlar; yalnızca http(s) (javascript: vb. bağlantı olamaz)."""
    return [OpsTool(k, n, d, urls[k]) for k, n, d in TOOLS
            if urls.get(k, "").startswith(("http://", "https://"))]
