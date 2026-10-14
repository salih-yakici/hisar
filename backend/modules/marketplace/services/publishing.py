"""Operatörün paket yayımı (MP adım 2, K3 a): depodaki paket → doğrula → mühürle → katalog.

Aynı içerik ikinci kez yayımlanmaz (özet aynıysa yalnızca görünürlük ve kitle güncellenir). Yeni içerik yeni sürüm
numarası ister: var olan sürümün üzerine yazılmaz, eski sürüme dönülmez (kurulumlar sürüme sabitlenir).
"""
from __future__ import annotations

from dataclasses import dataclass

from hisar_core.errors import AppError
from modules.marketplace.domain.package import PackageSource
from modules.marketplace.ports import CatalogWriter, Sealer, TenantIds


@dataclass(frozen=True)
class Published:
    slug: str
    version: int
    status: str                  # published | unchanged


class PackagePublisher:
    def __init__(self, writer: CatalogWriter, sealer: Sealer, tenant_ids: TenantIds) -> None:
        self._writer, self._sealer, self._tenant_ids = writer, sealer, tenant_ids

    async def publish(self, source: PackageSource, actor: str) -> Published:
        ids = await self._tenant_ids(source.audience) if source.audience else {}
        unknown = sorted(set(source.audience) - set(ids))
        if unknown:
            raise AppError("validation_error", 422, f"Paket: bilinmeyen kurum {', '.join(unknown)}")
        state = await self._writer.state(source.slug)
        versions = state.versions if state else {}
        if source.digest in versions.values():
            await self._writer.apply(source, None, tuple(ids.values()), actor)
            return Published(source.slug, source.version, "unchanged")
        if versions and source.version <= max(versions):
            raise AppError("package_version_exists", 409,
                           f"Paket: içerik değişti, sürüm {max(versions) + 1} ya da üstü olmalı")
        sealed = self._sealer.seal(source.sealed_bytes, source.context())
        await self._writer.apply(source, sealed, tuple(ids.values()), actor)
        return Published(source.slug, source.version, "published")
