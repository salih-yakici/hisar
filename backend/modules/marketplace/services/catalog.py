"""Pazaryeri kataloğu ve kurumun kurulumları (MP adım 3): `Catalog` + `Installations` uygulaması.

Görünürlük ve açma / kapama tek yerde: kurumda `marketplace_enabled` kapalıysa katalog boş, kurulum uçları 404 (varlık
sızdırılmaz, ANAYASA §7.3); `public` paket pazaryeri açık her kuruma, `private` / `internal` yalnızca kitledeki
kurumlara. Kurulum içeriği kopyalamaz; kurumun değerleri harness'in doğrulayıcısıyla (şema + kurumun kayıtları).
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from uuid import UUID

from hisar_core.errors import AppError, Shared
from hisar_core.limits import Limit
from modules.harness.contract import ContextValidator
from modules.marketplace.contract import Installation, InstalledAgent, InstallStatus, PackageCard
from modules.marketplace.ports import CatalogRow, MarketplaceStore
from modules.platform.contract import TenantLimits, normalize_groups

SLUG = re.compile(r"[a-z0-9][a-z0-9-]{1,62}")
_MISSING = "Bulunamadı"


class MarketplaceService:
    def __init__(self, store: MarketplaceStore, limits: TenantLimits, contexts: ContextValidator) -> None:
        self._store, self._limits, self._contexts = store, limits, contexts

    # --- katalog ---------------------------------------------------------------------------------------------
    async def list(self, tenant_id: UUID) -> list[PackageCard]:
        if not await self._enabled(tenant_id):
            return []
        return [r.card for r in await self._store.packages(tenant_id) if _visible(r)]

    async def get(self, tenant_id: UUID, package: str) -> PackageCard:
        return (await self._visible_row(tenant_id, package)).card

    # --- kurulumlar ------------------------------------------------------------------------------------------
    async def installations(self, tenant_id: UUID) -> list[Installation]:
        await self._require_enabled(tenant_id)
        return await self._store.installations(tenant_id)

    async def installation(self, tenant_id: UUID, slug: str) -> Installation:
        await self._require_enabled(tenant_id)
        return await self._installed(tenant_id, slug)

    async def install(self, tenant_id: UUID, package: str, slug: str, config: Mapping[str, object],
                      actor: str) -> Installation:
        row = await self._visible_row(tenant_id, package)
        if not SLUG.fullmatch(slug):
            raise AppError("validation_error", 422, "Kısa ad: küçük harf, rakam, tire (2–63)")
        cap = await self._limits.get(tenant_id, Limit.INSTALLATIONS_PER_TENANT)
        if await self._store.count_installations(tenant_id) >= cap:
            raise AppError("installation_limit_reached", 429, f"Kurum başına en çok {cap} kurulu ajan")
        clean = await self._contexts.validate(tenant_id, row.card.config_schema, config)
        return await self._store.add_installation(tenant_id, row.package_id, row.card.version, slug, clean, actor)

    async def configure(self, tenant_id: UUID, slug: str, config: Mapping[str, object]) -> Installation:
        await self._require_enabled(tenant_id)
        current = await self._installed(tenant_id, slug)
        schema = await self._store.version_schema(current.package, current.version)
        if schema is None:
            raise AppError.shared(Shared.NOT_FOUND, _MISSING)
        clean = await self._contexts.validate(tenant_id, schema, config)
        return await self._store.update_installation(tenant_id, slug, config=clean, status=InstallStatus.ACTIVE)

    async def upgrade(self, tenant_id: UUID, slug: str, config: Mapping[str, object] | None = None) -> Installation:
        await self._require_enabled(tenant_id)
        current = await self._installed(tenant_id, slug)
        row = await self._visible_row(tenant_id, current.package)
        if row.card.version == current.version and config is None:
            return current
        clean = await self._contexts.validate(tenant_id, row.card.config_schema,
                                              current.config if config is None else config)
        return await self._store.update_installation(tenant_id, slug, version=row.card.version, config=clean,
                                                     status=InstallStatus.ACTIVE)

    async def remove(self, tenant_id: UUID, slug: str) -> None:
        await self._require_enabled(tenant_id)
        if not await self._store.remove_installation(tenant_id, slug):
            raise AppError.shared(Shared.NOT_FOUND, _MISSING)

    async def set_access(self, tenant_id: UUID, slug: str, groups: list[str], actor: str) -> Installation:
        await self._require_enabled(tenant_id)
        clean = normalize_groups(groups, await self._limits.get(tenant_id, Limit.RESOURCE_GROUPS_MAX))
        return await self._store.set_access(tenant_id, slug, clean, actor)

    # --- iç ------------------------------------------------------------------------------------------------
    async def _enabled(self, tenant_id: UUID) -> bool:
        return bool(await self._limits.get(tenant_id, Limit.MARKETPLACE_ENABLED))

    async def _require_enabled(self, tenant_id: UUID) -> None:
        if not await self._enabled(tenant_id):
            raise AppError.shared(Shared.NOT_FOUND, _MISSING)

    async def _visible_row(self, tenant_id: UUID, package: str) -> CatalogRow:
        await self._require_enabled(tenant_id)
        row = await self._store.package(tenant_id, package)
        if row is None or not _visible(row):
            raise AppError.shared(Shared.NOT_FOUND, _MISSING)
        return row

    async def _installed(self, tenant_id: UUID, slug: str) -> Installation:
        found = await self._store.installation(tenant_id, slug)
        if found is None:
            raise AppError.shared(Shared.NOT_FOUND, _MISSING)
        return found


def _visible(row: CatalogRow) -> bool:
    return row.visibility == "public" or row.in_audience


class InstalledAgentDirectory:
    """`InstalledAgents` (harness'in yüzü, MP adım 4): pazaryeri kapalı kurumda kurulu ajan yok sayılır."""

    def __init__(self, store: MarketplaceStore, limits: TenantLimits) -> None:
        self._store, self._limits = store, limits

    async def _enabled(self, tenant_id: UUID) -> bool:
        return bool(await self._limits.get(tenant_id, Limit.MARKETPLACE_ENABLED))

    async def search(self, tenant_id: UUID, *, name: str | None, sort: str, descending: bool, limit: int,
                     offset: int) -> list[InstalledAgent]:
        if not await self._enabled(tenant_id):
            return []
        return await self._store.agents(tenant_id, name=name, sort=sort, descending=descending, limit=limit,
                                        offset=offset)

    async def count(self, tenant_id: UUID, name: str | None) -> int:
        return await self._store.count_agents(tenant_id, name) if await self._enabled(tenant_id) else 0

    async def get(self, tenant_id: UUID, slug: str) -> InstalledAgent | None:
        return await self._store.agent(tenant_id, slug) if await self._enabled(tenant_id) else None
