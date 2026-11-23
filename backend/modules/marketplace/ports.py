"""marketplace modülünün dış bağımlılıkları (ANAYASA §4)."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Protocol
from uuid import UUID

from modules.harness.contract import ConfigSchema
from modules.marketplace.contract import Installation, InstalledAgent, PackageCard
from modules.marketplace.domain.package import PackageSource

# Kurumların kısa adı → kimlik (platformun kiracı dizini; operatör bağlamasında verilir); bilinmeyen dönmez
TenantIds = Callable[[tuple[str, ...]], Awaitable[dict[str, UUID]]]


class Sealer(Protocol):
    """Açık anahtarla mühür (`hisar_core.sealedbox.SealedBox`); açamaz."""

    def seal(self, plaintext: bytes, context: str) -> str: ...


@dataclass(frozen=True)
class PackageState:
    """Katalogdaki paketin yayım durumu: sürüm → içerik özeti."""
    versions: dict[int, str] = field(default_factory=dict[int, str])


class CatalogWriter(Protocol):
    """Operatörün katalog yazımı (`hisar_ops`). Bir paketin yayımı tek transaction'da."""

    async def state(self, slug: str) -> PackageState | None: ...

    async def apply(self, source: PackageSource, sealed: str | None, audience: tuple[UUID, ...], actor: str) -> None:
        """Yayıncı + paket (görünürlük, tür) yazılır; `sealed` verildiyse yeni sürüm; kitle yeniden kurulur."""
        ...


@dataclass(frozen=True)
class CatalogRow:
    """Katalogdaki paketin son sürümü ve kurumun kitlede olup olmadığı (görünürlük kararı serviste)."""
    package_id: UUID
    visibility: str
    in_audience: bool
    card: PackageCard


class MarketplaceStore(Protocol):
    """Kurumun bakışıyla katalog (yalnızca okuma; içerik sütunu hiç seçilmez) ve kurumun kurulumları (RLS)."""

    async def packages(self, tenant_id: UUID) -> list[CatalogRow]: ...

    async def package(self, tenant_id: UUID, slug: str) -> CatalogRow | None: ...

    async def version_schema(self, package: str, version: int) -> ConfigSchema | None: ...

    async def installations(self, tenant_id: UUID) -> list[Installation]: ...

    async def installation(self, tenant_id: UUID, slug: str) -> Installation | None: ...

    async def count_installations(self, tenant_id: UUID) -> int: ...

    async def add_installation(self, tenant_id: UUID, package_id: UUID, version: int, slug: str,
                               config: dict[str, object], actor: str) -> Installation:
        """Kısa ad kurumda varsa AppError(installation_exists, 409)."""
        ...

    async def update_installation(self, tenant_id: UUID, slug: str, *, version: int | None = None,
                                  config: dict[str, object] | None = None,
                                  status: str | None = None) -> Installation: ...

    async def remove_installation(self, tenant_id: UUID, slug: str) -> bool: ...

    async def set_access(self, tenant_id: UUID, slug: str, groups: tuple[str, ...], actor: str) -> Installation:
        """Kullanır grupları + denetim `installation.access` aynı transaction'da (değiştiyse). Yoksa not_found."""
        ...

    # Harness'in yüzü (MP adım 4): kurulu ajan + mühürlü içerik (pazaryeri bayrağı serviste)
    async def agents(self, tenant_id: UUID, *, name: str | None, sort: str, descending: bool, limit: int,
                     offset: int) -> list[InstalledAgent]: ...

    async def count_agents(self, tenant_id: UUID, name: str | None) -> int: ...

    async def agent(self, tenant_id: UUID, slug: str) -> InstalledAgent | None: ...
