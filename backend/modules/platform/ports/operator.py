"""platform modülünün operatör tarafı bağımlılıkları (ADR-029): kurum realm'leri ve kimlik sağlayıcı yönetimi,
LiteLLM takımları ve anahtarları, kiracılar arası dizin, onay kilidi, kullanıcı daveti, MCP onay kuyruğu."""
from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from modules.platform.contract import (
    TenantStatus,
)
from modules.platform.domain.billing import Billing
from modules.platform.domain.roles import AccessSources, TenantGroup, TenantRole
from modules.platform.domain.sso_groups import SsoLink, SsoRule


class TenantRealms(Protocol):
    """Kurum başına Keycloak realm'i (YT1, ADR-092) — hepsi idempotent (saga adımları)."""

    def realm_name(self, slug: str) -> str:
        """Kurumun realm adı (denetim ayrıntısı için)."""
        ...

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

    async def list_roles(self, slug: str) -> list[TenantRole]:
        """Sistem ve kurum rolleri (hazır rol açılışı, RS)."""
        ...

    async def create_role(self, slug: str, role: TenantRole) -> None:
        """Aynı adlı rol varsa AppError(role_exists)."""
        ...

    async def realm_attribute(self, slug: str, key: str) -> str | None:
        """Realm özniteliği (RS: hazır rol işareti); yoksa None."""
        ...

    async def set_realm_attribute(self, slug: str, key: str, value: str) -> None:
        """Realm özniteliğini yazar; diğer öznitelikler korunur."""
        ...


class SsoIdentityAdmin(Protocol):
    """Kurum kimlik sağlayıcısı kurumun Keycloak realm'inde (ADR-034, YT1) — yalnızca ops-api; hepsi idempotent.
    `slug` kurumun kısa adıdır (realm `t-<kısa ad>`)."""

    async def import_idp_config(self, slug: str, protocol: str, metadata_url: str) -> dict[str, str]:
        """Keycloak meta veri adresini okur, sağlayıcı ayarını döner; okunamazsa AppError."""
        ...

    async def ensure_idp(self, slug: str, representation: dict[str, Any], mappers: list[dict[str, Any]]) -> None:
        """Sağlayıcıyı kurum realm'ine kurar ya da günceller, eşleyicileri yeniler (var olan grup eşlemesi korunur,
        yeni protokol / grup talebiyle yeniden yazılır; YT2 K7)."""
        ...

    async def remove_idp(self, slug: str, idp_alias: str) -> None: ...

    async def migrate_group_map(self, slug: str, link: SsoLink, legacy: dict[str, str]) -> list[str]:
        """Geçiş (ANAYASA §15.30): YT2 öncesi uygulamadaki grup eşlemesini Keycloak IdP eşleyicisine taşır."""
        ...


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

    async def list(self, status: TenantStatus | None = None) -> list[dict[str, Any]]: ...

    async def stats(self) -> list[dict[str, Any]]:
        """Kurum başına SAYILAR + LiteLLM takımı + fiyat (göç 0017/0018); içerik yok."""
        ...

    async def set_billing(self, tenant_id: UUID, billing: Billing, actor: str) -> None:
        """set_tenant_billing() (göç 0018): yalnızca hisar_ops; denetim kaydı aynı işlemde."""
        ...

    async def assistant_health(self, since: datetime) -> list[dict[str, Any]]:
        """assistant_ops_health() (göç 0023, 0027): kurum + asistan başına yalnızca sayılar (ADR-032, ADR-036)."""
        ...

    async def sso_queue(self) -> list[dict[str, Any]]:
        """tenant_sso_queue() (göç 0025): bekleyen ve canlı SSO bağlantıları; sır yok."""
        ...


class IdentityUsers(Protocol):
    """Kurum realm'inin kullanıcıları (YT1, ADR-092) — portalda `hisar-realm-admin` (yalnızca o realm). Kurum
    realm'inde kendi kendine kayıt kapalı: hesabı yalnızca kurulum ve davet açar (eski Y1 devralma riski yok)."""

    async def ensure_user(self, slug: str, email: str, roles: tuple[str, ...] = (),
                          *, verified: bool = True) -> tuple[str, bool]:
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


class RealmRoles(Protocol):
    """Kurum realm'inin rolleri (YT2 K2): kurum rolü `hisar-portal`'da bileşik istemci rolü `rol:k-<anahtar>`.
    `slug` kurumun kısa adı (realm `t-<kısa ad>`). Kurallar (K4) serviste."""

    async def list_roles(self, slug: str) -> list[TenantRole]:
        """Sistem ve kurum rolleri, izin içerikleriyle (izin rolleri değil)."""
        ...

    async def role(self, slug: str, name: str) -> TenantRole | None: ...
    async def create_role(self, slug: str, role: TenantRole) -> None:
        """Aynı adlı rol varsa AppError(role_exists)."""
        ...

    async def update_role(self, slug: str, role: TenantRole) -> None: ...
    async def delete_role(self, slug: str, name: str) -> None: ...
    async def role_holders(self, slug: str, name: str) -> tuple[list[str], list[str]]:
        """Rolü doğrudan taşıyan kişiler (`sub`) ve gruplar (ad)."""
        ...

    async def grant_role(self, slug: str, subject: str, name: str) -> None: ...
    async def revoke_role(self, slug: str, subject: str, name: str) -> None: ...
    async def access_sources(self, slug: str, subject: str) -> AccessSources: ...
    async def effective_permissions(self, slug: str, subject: str) -> frozenset[str]: ...


class RealmGroups(Protocol):
    """Kurum realm'inin grupları (YT2 K1): grupların kaynağı; `users.groups` izdüşüm. Olmayan grup üzerinde işlem
    AppError(group_not_found)."""

    async def list_groups(self, slug: str) -> list[TenantGroup]: ...
    async def group(self, slug: str, name: str) -> TenantGroup | None: ...
    async def create_group(self, slug: str, name: str) -> None:
        """Aynı adlı grup varsa AppError(group_exists)."""
        ...

    async def delete_group(self, slug: str, name: str) -> None: ...
    async def group_members(self, slug: str, name: str) -> list[str]: ...
    async def add_member(self, slug: str, name: str, subject: str) -> None: ...
    async def remove_member(self, slug: str, name: str, subject: str) -> None: ...
    async def user_groups(self, slug: str, subject: str) -> tuple[str, ...]: ...
    async def set_group_roles(self, slug: str, name: str, roles: tuple[str, ...]) -> None:
        """Grubun bileşik rolleri tam olarak `roles` olur."""
        ...

    async def group_permissions(self, slug: str, name: str) -> frozenset[str]:
        """Grubun rollerinden gelen etkin izinler."""
        ...

    async def sso_link(self, slug: str) -> SsoLink | None:
        """Keycloak'ta çalışan kurum sağlayıcısı (protokol, onaylı grup talebi); yoksa None (YT2 K7)."""
        ...

    async def group_sso_rules(self, slug: str, name: str) -> tuple[SsoRule, ...]: ...

    async def set_group_sso_rules(self, slug: str, name: str, link: SsoLink | None,
                                  rules: tuple[SsoRule, ...]) -> None:
        """Grubun SSO eşlemesi tam olarak `rules` olur (YT3 K5); sağlayıcı yokken kural yazmak
        AppError(sso_not_live)."""
        ...


class RealmGroupSync(RealmGroups, Protocol):
    """Grupların Keycloak'a taşınması ve izdüşüm uzlaştırması (YT2 §5.4; ops `kc-sync-realms`, `hisar-provisioner`)."""

    async def has_user(self, slug: str, subject: str) -> bool: ...


class RealmAdmin(IdentityUsers, RealmRoles, RealmGroups, Protocol):
    """Portalın kurum realm'i yönetim kimliği (`hisar-realm-admin`): üç işlem kümesi tek istemcide."""


class McpReviewQueue(Protocol):
    """Operatörün MCP onay kuyruğu (connections verisi, kiracılar arası; uygulama connections adaptöründe)."""

    async def pending(self) -> list[dict[str, Any]]: ...

    async def tenant_of(self, connection_id: UUID) -> UUID | None: ...
