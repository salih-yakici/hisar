"""platform kayıtları (M6): kiracı, üye, dizin kaydı, anahtar amaçları ve diğer modüllerin aynı işlemde okuduğu dar
arayüzler (üye, kiracı hesabı). Kiracı işlemi bunları `users` / `tenants` alanlarında sağlar."""
from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from enum import StrEnum
from typing import ClassVar, Protocol
from uuid import UUID

from hisar_core.identity import Role
from hisar_core.permissions import Perm, expand, permissions_for_role
from hisar_core.resource_access import effective_groups

PORTAL_CHAT_PURPOSE = "portal-chat"
# Portalın kullanıcısız işi (değerlendirme koşusu; SG F2 K3): sohbet anahtarı gibi, kurum belirteci istenmez
PORTAL_JOB_PURPOSE = "portal-job"
TASK_PURPOSE = "task"                 # otonom görev anahtarı (OT O1): sahibinin kimliğiyle, yazmasız


EMBED_PURPOSE = "embed"                 # gömme oturumunun kısa ömürlü anahtarı (ADR-020); listede görünmez
# Telefon görüşmesinin kişisiz anahtarı (TEL K1, ADR-106): tek asistana bağlı (gömme emsali), grupsuz, yöneticisiz;
# kurum belirteci istenmez, harness kanalı her zaman VOICE (yazmasız). Bağlı asistan yalnızca üst veride (master key)
PHONE_PURPOSE = "voice-phone"
# Kurumun yargıç anahtarı (KS, K1): yalnızca guard-service üretir (litellm-admin kuralı, adım 9a); korumadan çıkar
GUARD_JUDGE_PURPOSE = "guard-judge"
# Yargıç anahtarının kapattığı genel koruyucular (LiteLLM `default_on`; geçit yapılandırması adım 20): yargıç çağrısı
# yeniden korumaya takılmasın (yönlendirme koruyucusu KYR, ADR-104 Ek 6 madde 2: yargıç döngüsü kapanır)
GUARD_JUDGE_OPT_OUT = ("hisar-koruma", "hisar-koruma-anlam", "hisar-koruma-yonlendir")
GUARD_JUDGE_ALIAS = "koruma"            # anahtar takma adı "<kısa ad>/koruma-<ek>": analitikte "Koruma" satırı


INTERNAL_PURPOSES = frozenset({PORTAL_CHAT_PURPOSE, PORTAL_JOB_PURPOSE, EMBED_PURPOSE, GUARD_JUDGE_PURPOSE,
                               PHONE_PURPOSE, "system-ingest"})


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
    groups: tuple[str, ...]           # doğrudan üyelikler (grup yolu; Keycloak izdüşümü, YT3 K4)
    # Etkin izinler (YT; Keycloak'ın izdüşümü, kapsananlar dahil). Oturumu olmayan kararlar buna bakar, role değil.
    permissions: frozenset[str] | None = None

    @property
    def effective_permissions(self) -> frozenset[str]:
        """İzdüşüm yoksa (henüz yazılmamış) sistem rolünün varsayılanı."""
        return expand(self.permissions) if self.permissions is not None else permissions_for_role(self.role.value)

    def can(self, permission: Perm) -> bool:
        return permission.value in self.effective_permissions

    @property
    def access_groups(self) -> tuple[str, ...]:
        """Erişim kararının grupları (YT3 K4): üyelikler üst yollarıyla açılmış. Oturumu olmayan kararlar (görev
        sahibi) bunu kullanır; oturumdakiler kurum belirtecinden aynı açmayla gelir."""
        return effective_groups(self.groups)


@dataclass(frozen=True)
class UserRemoved:
    """Kullanıcı kurumdan çıkarıldı. Tüketici: connections (geçitte kullanıcı adına saklanan MCP belirteçleri,
    ADR-072), harness (bellek, bekleyen onay). Yalnızca kimlik taşır. Anahtarda üyelik kimliği: çıkarılıp geri eklenen
    kişi yeniden çıkarılınca iş yeniden üretilir."""
    NAME: ClassVar[str] = "platform.user_removed"
    tenant_id: UUID
    subject: str
    membership_id: UUID

    @property
    def key(self) -> str:
        return f"{self.tenant_id}:{self.subject}:{self.membership_id}"

    def args(self) -> tuple[str, ...]:
        return (str(self.tenant_id), self.subject)


# Kişi ve grup aramasında metnin uzunluğu; `@` öncesi alt sınırın altındaysa kişi aranmaz (`a@` ile dökülmez)
MEMBER_QUERY_MIN, MEMBER_QUERY_MAX = 2, 100


@dataclass(frozen=True)
class MemberMatches:
    """Kişi aramasının sonucu (PPY): yalnızca kimlik, e-posta ve grup yolu; rol, izin ve üyelik dönmez."""
    people: tuple[tuple[UUID, str], ...] = ()       # (users.id, e-posta)
    groups: tuple[str, ...] = ()


class Members(Protocol):
    """Kiracının üyeleri (aynı işlemde): işlemi yapan kullanıcı, yönetici listesi, paylaşımın kişi araması (PPY)."""

    async def get_by_subject(self, subject: str) -> User | None: ...

    async def list(self) -> list[User]: ...

    async def emails(self, user_ids: Collection[UUID]) -> dict[UUID, str]:
        """Kimlik → e-posta; bu kurumun üyesi olmayan kimlik sonuçta yoktur (başka kurumunki dahil)."""
        ...

    async def known_groups(self, paths: Collection[str]) -> frozenset[str]:
        """Verilen yollardan kurumda üyesi (alt grubunda dahil) olanlar. Üyesi olmayan grup izdüşümde yoktur."""
        ...

    async def search(self, query: str, limit: int) -> MemberMatches:
        """E-postanın `@` öncesinde ve grup yolunda arama; kişi ve grup için ayrı ayrı en çok `limit`. Joker yok.
        `@` öncesi `MEMBER_QUERY_MIN` karakterden kısaysa kişi dönmez."""
        ...


class TenantAccount(Protocol):
    """Kiracı kaydı ve LiteLLM takımı (aynı işlemde): kısa ad, durum, harcamanın takımı."""

    async def get(self) -> Tenant | None: ...

    async def litellm_team(self) -> str | None: ...

    async def timezone(self) -> str:
        """Kurumun saat dilimi (IANA adı); ayarlanmamışsa kurulum varsayılanı (DZ3 A5). Görev zamanlaması, günlük
        kota, aylık bütçe, analitik gün / saat ve gece penceresi bununla hesaplanır."""
        ...


class TenantRecord(Protocol):
    async def get(self) -> Tenant | None: ...


async def current_tenant(tenants: TenantRecord) -> Tenant:
    """Kiracı işleminin kendi kaydı. İşlem kiracının bağlamında açılır; kaydın olmaması tutarsızlıktır (500)."""
    tenant = await tenants.get()
    if tenant is None:
        raise LookupError("kiracı işleminde kiracı kaydı yok")
    return tenant


@dataclass(frozen=True)
class TenantTimezoneChanged:
    """Kurumun saat dilimi değişti (DZ3 A5). Tüketici: harness (görevlerin DBOS cron kayıtları yeni dilimle yeniden
    kurulur). Yalnızca kimlik; anahtarda değişiklik kimliği (her değişiklik ayrı iş, hepsi o anki dilimi yazar)."""
    NAME: ClassVar[str] = "platform.tenant_timezone_changed"
    tenant_id: UUID
    change_id: str

    @property
    def key(self) -> str:
        return f"{self.tenant_id}:{self.change_id}"

    def args(self) -> tuple[str, ...]:
        return (str(self.tenant_id),)
