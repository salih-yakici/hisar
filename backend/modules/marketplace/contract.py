"""marketplace sözleşmesi (ANAYASA §2, B2; MP): ajan paketi kataloğu ve kurumun kurulumları.

Paketin üç parçası: **kart** (ad, açıklama, kategori, sürüm notu — kuruma görünür), **mühürlü içerik** (talimat,
skill'ler, araç gereksinimleri, alt ajanlar — yalnızca harness açar; platformun açık anahtarıyla şifreli, MP MK2) ve
**yapılandırma şeması** (kurumun dolduracağı alanlar; harness sözleşmesinin `ConfigSchema`'sı). Kurulum içeriği
kopyalamaz: kurumun değerleri kurulumda, içerik pakette kalır.

Görünürlük (tek yerde, `services/catalog.py`): kurumda `marketplace_enabled` kapalıysa katalog boş ve kurulum yok
(404); `public` paket pazaryeri açık her kuruma, `private` ve `internal` yalnızca kitle listesindeki kurumlara
(`internal`: platformun kendi test paketleri; test kurumu operatörün listesine eklediği kurum). Bu sözleşme içerik
taşımaz: mühürlü içerik yalnızca harness'in kaynağında açılır (MP adım 4).
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any, ClassVar, Protocol
from uuid import UUID

from modules.harness.contract import ConfigSchema

VISIBILITIES = ("public", "private", "internal")   # internal: yalnızca platform (şablon paket, testler)


class PackageKind(StrEnum):
    OPEN = "open"            # kurum kendi asistanına çatallayabilir (açılışta, §15)
    SEALED = "sealed"


class PublisherKind(StrEnum):
    HISAR = "hisar"
    PARTNER = "partner"


class InstallStatus(StrEnum):
    ACTIVE = "active"
    NEEDS_CONFIG = "needs_config"      # değerler artık geçersiz (ör. koleksiyon silindi)


PACKAGE_KINDS = tuple(PackageKind)
PUBLISHER_KINDS = tuple(PublisherKind)

INSTALL_STATUSES = tuple(InstallStatus)


@dataclass(frozen=True)
class PackageCard:
    """Kuruma görünen paket (içeriksiz): kart, yayıncı, son görünür sürüm ve yapılandırma şeması."""
    slug: str
    publisher: str
    kind: PackageKind
    version: int
    name: str
    description: str
    category: str | None
    release_note: str | None
    config_schema: ConfigSchema
    published_at: datetime


@dataclass(frozen=True)
class Installation:
    """Kurumun kurulumu: `agent:<slug>` ile çağrılır (MP MK5). `config` kurumun değerleri (kendi verisi)."""
    id: UUID
    slug: str
    package: str
    version: int
    config: Mapping[str, object] = field(default_factory=dict[str, object])
    status: InstallStatus = InstallStatus.ACTIVE
    installed_by: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None
    allowed_groups: tuple[str, ...] = ()     # kullanabilen gruplar (YT3 K9): boş = herkes; marketplace.manage yazar


@dataclass(frozen=True)
class InstallationRemoved:
    """Kurulum kaldırıldı (MP adım 4b). Tüketici: harness (kurulu ajanın karar bekleyen onayları düşer; koşu özetleri
    kalır). Veriyle aynı transaction'da; yalnızca kimlik."""
    NAME: ClassVar[str] = "marketplace.installation_removed"
    tenant_id: UUID
    installation_id: UUID
    slug: str

    @property
    def key(self) -> str:
        return str(self.installation_id)

    def args(self) -> tuple[str, ...]:
        return (str(self.tenant_id), self.slug)


class Catalog(Protocol):
    async def list(self, tenant_id: UUID) -> list[PackageCard]:
        """Kurumun görebildiği paketler; pazaryeri kapalıysa boş."""
        ...

    async def get(self, tenant_id: UUID, package: str) -> PackageCard:
        """Görünmüyorsa (ya da pazaryeri kapalıysa) AppError(not_found, 404)."""
        ...


class Installations(Protocol):
    """Kurumun kurulumları (owner / admin yetkisi çağıranda). Pazaryeri kapalıysa hepsi 404."""

    async def installations(self, tenant_id: UUID) -> list[Installation]: ...

    async def installation(self, tenant_id: UUID, slug: str) -> Installation: ...

    async def install(self, tenant_id: UUID, package: str, slug: str, config: Mapping[str, object],
                      actor: str) -> Installation:
        """Son görünür sürümü kurar; değerler şemayla ve kurumun kayıtlarıyla doğrulanır (`config_invalid`)."""
        ...

    async def configure(self, tenant_id: UUID, slug: str, config: Mapping[str, object]) -> Installation: ...

    async def upgrade(self, tenant_id: UUID, slug: str, config: Mapping[str, object] | None = None) -> Installation:
        """Son görünür sürüme geçer; değerler (`config` ya da mevcut) yeni şemayla doğrulanır. Geçersizse
        `config_invalid` ve hiçbir şey değişmez (eski sürüm çalışmaya devam eder)."""
        ...

    async def remove(self, tenant_id: UUID, slug: str) -> None: ...

    async def set_access(self, tenant_id: UUID, slug: str, groups: list[str], actor: str) -> Installation:
        """Kullanır grupları (YT3 K9; çağıranda marketplace.manage): boş = kurumdaki herkes, en çok
        `resource_groups_max`. Denetim `installation.access`. Gruba kısıtlı kurulu ajan katalogda (Agent Protocol)
        görünmez, çağrısı grubu dışındakine 404; API anahtarı kanalında kapalı."""
        ...


# (açık transaction, kiracı) → MarketplaceTables (.group_refs: grup silmede sayım / temizlik, YT3 K6). SQL
# modülün adaptörlerinde; bileşimin kiracı işlemi kurar (platform grup silerken aynı işlemde).
MarketplaceTablesFor = Callable[[Any, UUID], Any]


class Marketplace(Catalog, Installations, Protocol):
    """Portalın pazaryeri uçlarının gördüğü tek yüzey (katalog + kurulumlar)."""


# --- Harness'in gördüğü yüz (MP adım 4): kurulu ajan + mühürlü içerik ------------------------------------------
# Yalnızca harness bağlamasında kurulur; içeriği açan gizli anahtar harness'tedir (MK2). Pazaryeri kapalı kurumda
# kurulu ajan yok sayılır (çağrılamaz, aramada görünmez).


@dataclass(frozen=True)
class InstalledAgent:
    """Kurulu ajan (`agent:<slug>`): kart, kurulu sürümün şeması, kurumun değerleri ve mühürlü içerik."""
    id: UUID
    slug: str
    name: str
    description: str
    package: str
    version: int
    kind: PackageKind
    hide_tools: bool                   # koşu izinde araç adları da gizli (MK4)
    config: Mapping[str, object]
    status: InstallStatus
    config_schema: ConfigSchema
    sealed_content: str                # SealedBox metni; bağlamı `seal_context`
    created_at: datetime
    updated_at: datetime
    allowed_groups: tuple[str, ...] = ()   # kullanabilen gruplar (YT3 K9); harness `CallerKey.may_use` uygular

    @property
    def seal_context(self) -> str:
        return f"{self.package}:{self.version}"


class InstalledAgents(Protocol):
    async def search(self, tenant_id: UUID, *, name: str | None, sort: str, descending: bool, limit: int,
                     offset: int) -> list[InstalledAgent]:
        """`name` alt dize (`fold_name`), `sort` harness'in AGENT_SORTS'u."""
        ...

    async def count(self, tenant_id: UUID, name: str | None) -> int: ...

    async def get(self, tenant_id: UUID, slug: str) -> InstalledAgent | None:
        """Gruplu olanlar dahil (çözümleme kuralı çağırana uygular); `search` / `count` yalnızca grupsuzlar."""
        ...
