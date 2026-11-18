"""platform modülünün operatör tarafı bağımlılıkları (ADR-029): Keycloak organizasyon / kimlik sağlayıcı yönetimi,
LiteLLM takımları ve anahtarları, kiracılar arası dizin, onay kilidi, kullanıcı daveti, MCP onay kuyruğu."""
from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol
from uuid import UUID

from modules.platform.contract import (
    TenantStatus,
)
from modules.platform.domain.billing import Billing


class OrganizationAdmin(Protocol):
    """Keycloak Organizations — hepsi idempotent (saga adımları, ANAYASA §5)."""

    async def ensure_org(self, alias: str, name: str, tenant_id: UUID, known: str | None) -> str:
        """Kısa adla bulur, yoksa kuruma bağlı oluşturur; organizasyon id'sini döner. Var olan organizasyon yalnızca
        bu kurumunsa (kayıttaki `known` ya da organizasyondaki kurum kimliği) benimsenir, değilse identity_conflict."""
        ...

    async def ensure_member(self, org_id: str, user_id: str) -> None: ...


class TenantRealms(Protocol):
    """Kurum başına Keycloak realm'i (YT1, ADR-092) — hepsi idempotent (saga adımları)."""

    async def ensure(self, slug: str, tenant_id: UUID, display_name: str) -> list[str]:
        """Realm yoksa şablondan açar, her durumda eşitler; değişiklik listesi (değer yok)."""
        ...

    async def ensure_user(self, slug: str, email: str, roles: tuple[str, ...]) -> tuple[str, bool]:
        """Kurum realm'inde e-postayla kullanıcı; yoksa açar. Verilen sistem / kurum rollerini atar.
        (kimlik `sub`, parola belirlemesi gerekiyor mu — parolası yok) döner."""
        ...

    async def send_setup_email(self, slug: str, subject: str) -> None:
        """Parola belirleme e-postası (kurum realm'inin teması ve SMTP'siyle)."""
        ...

    async def set_role(self, slug: str, subject: str, role: str) -> bool:
        """Tek sistem rolü (`rol:<role>`); değiştiyse oturumları kapanır."""
        ...

    async def has_user(self, slug: str, subject: str) -> bool: ...

    async def effective_permissions(self, slug: str, subject: str) -> frozenset[str]:
        """Kişinin realm'deki etkin izinleri (uzlaştırma: `users.permissions`)."""
        ...

    async def system_roles(self, slug: str, roles: tuple[str, ...]) -> dict[str, str]:
        """Sistem rolü olan hesaplar: `sub` → rol; `roles` en yetkiliden başlar (çakışmada o kazanır)."""
        ...

    async def remove(self, slug: str, subject: str) -> None: ...

    async def import_user(self, slug: str, representation: dict) -> None:
        """Hesabı kimliğiyle (`id`) içeri alır (Keycloak kısmi içe aktarma; taşıma, YT1 §6)."""
        ...

    async def identity_providers(self, slug: str) -> set[str]:
        """Realm'deki kimlik sağlayıcı takma adları (federe bağlantı yalnızca sağlayıcı varsa taşınır)."""
        ...


class LegacyIdentityUsers(Protocol):
    """Başvuru realm'indeki (`hisar`) eski kurum hesapları — yalnızca taşıma (YT1 §6), ops-api."""

    async def export_user(self, subject: str) -> dict | None:
        """Hesabın temsili (federe bağlantılarla); yoksa None. Parola özeti yönetim API'sinden gelmez."""
        ...

    async def delete_user(self, subject: str) -> None: ...

    async def restore_user(self, representation: dict) -> None:
        """Yedekten aynı kimlikle geri alma (kısmi içe aktarma)."""
        ...


class SsoIdentityAdmin(Protocol):
    """Kurum kimlik sağlayıcısı kurumun Keycloak realm'inde (ADR-034, YT1) — yalnızca ops-api; hepsi idempotent.
    `org_alias` kurumun kısa adıdır (realm `t-<kısa ad>`)."""

    async def import_idp_config(self, slug: str, protocol: str, metadata_url: str) -> dict[str, str]:
        """Keycloak meta veri adresini okur, sağlayıcı ayarını döner; okunamazsa AppError."""
        ...

    async def ensure_idp(self, org_alias: str, representation: dict, mappers: list[dict], domain: str) -> None:
        """Sağlayıcıyı kurar ya da günceller, eşleyicileri yeniler, organizasyona bağlar, alanı doğrulanmış ekler."""
        ...

    async def remove_idp(self, org_alias: str, idp_alias: str, domain: str) -> None: ...


class TeamAdmin(Protocol):
    """LiteLLM takımları (operatör). Takım adı benzersiz değil: metadata.tenant_id ile aranır."""

    async def ensure_team(self, tenant_id: UUID, slug: str) -> str: ...

    async def suspend_team(self, team_id: str) -> int:
        """Takımın her anahtarını engeller (anında, ölçüldü) + takımı engeller. Engellenen sayısı."""
        ...

    async def reactivate_team(self, team_id: str) -> int: ...


    async def set_team_budget(self, team_id: str, max_budget: float | None) -> None:
        """Aylık takım bütçesi LİSTE biriminde (kurum bütçesi / çarpan); None = sınırsız (ADR-030)."""
        ...

    async def set_team_rate(self, team_id: str, tpm: int, rpm: int) -> None:
        """Takım hız sınırı (kısıtlar team_tpm / team_rpm); 0 = sınırsız."""
        ...


class ProvisioningLock(Protocol):
    """Onayları sıralar (ADR-014 madde 7). Kilit alınamazsa AppError(provisioning_in_progress)."""

    def __call__(self) -> AbstractAsyncContextManager[None]: ...


class OpsDirectory(Protocol):
    """Operatör aracı: kiracılar arası listeleme, hisar_ops ile (uygulama rolüne verilmez)."""

    async def list(self, status: TenantStatus | None = None) -> list[dict]: ...

    async def stats(self) -> list[dict]:
        """Kurum başına SAYILAR + LiteLLM takımı + fiyat (göç 0017/0018); içerik yok."""
        ...

    async def set_billing(self, tenant_id: UUID, billing: Billing, actor: str) -> None:
        """set_tenant_billing() (göç 0018): yalnızca hisar_ops; denetim kaydı aynı işlemde."""
        ...

    async def assistant_health(self, since: datetime) -> list[dict]:
        """assistant_ops_health() (göç 0023, 0027): kurum + asistan başına yalnızca sayılar (ADR-032, ADR-036)."""
        ...

    async def sso_queue(self) -> list[dict]:
        """tenant_sso_queue() (göç 0025): bekleyen ve canlı SSO bağlantıları; sır yok."""
        ...


class IdentityUsers(Protocol):
    """Kurum realm'inin kullanıcıları (YT1, ADR-092) — portalda `hisar-realm-admin` (yalnızca o realm). Kurum
    realm'inde kendi kendine kayıt kapalı: hesabı yalnızca kurulum ve davet açar (eski Y1 devralma riski yok)."""

    async def ensure_user(self, slug: str, email: str, roles: tuple[str, ...] = (),
                          verified: bool = True) -> tuple[str, bool]:
        """E-postayla bulur, yoksa açar. (kimlik `sub`, kurulum e-postası gerekiyor mu — parolası yok)."""
        ...

    async def set_role(self, slug: str, subject: str, role: str) -> bool:
        """Tek sistem rolü (`rol:<role>`); değiştiyse oturumları kapanır (izinler belirteçte). Değişti mi."""
        ...

    async def effective_permissions(self, slug: str, subject: str) -> frozenset[str]:
        """Kişinin realm'deki etkin izinleri (rolleri ve grupları üzerinden; Keycloak çözer)."""
        ...

    async def send_setup_email(self, slug: str, subject: str) -> None:
        """Parola belirleme bağlantısı (kurum realm'inin teması ve SMTP'siyle)."""
        ...

    async def remove(self, slug: str, subject: str) -> None:
        """Kurumdan çıkarma: hesap yalnızca bu realm'de, silinir."""
        ...


class McpReviewQueue(Protocol):
    """Operatörün MCP onay kuyruğu (connections verisi, kiracılar arası; uygulama connections adaptöründe)."""

    async def pending(self) -> list[dict]: ...

    async def tenant_of(self, connection_id) -> object | None: ...
