"""marketplace modülünün dış bağımlılıkları (ANAYASA §4)."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Protocol
from uuid import UUID

from modules.marketplace.domain.package import PackageSource

# Kurumların kısa adı → kimlik (platformun kiracı dizini; operatör bağlamasında verilir); bilinmeyen dönmez
TenantIds = Callable[[tuple[str, ...]], Awaitable[dict[str, UUID]]]


class Sealer(Protocol):
    """Açık anahtarla mühür (`hisar_core.sealedbox.SealedBox`); açamaz."""

    def seal(self, plaintext: bytes, context: str) -> str: ...


@dataclass(frozen=True)
class PackageState:
    """Katalogdaki paketin yayım durumu: sürüm → içerik özeti."""
    versions: dict[int, str] = field(default_factory=dict)


class CatalogWriter(Protocol):
    """Operatörün katalog yazımı (`hisar_ops`). Bir paketin yayımı tek transaction'da."""

    async def state(self, slug: str) -> PackageState | None: ...

    async def apply(self, source: PackageSource, sealed: str | None, audience: tuple[UUID, ...], actor: str) -> None:
        """Yayıncı + paket (görünürlük, tür) yazılır; `sealed` verildiyse yeni sürüm; kitle yeniden kurulur."""
        ...
