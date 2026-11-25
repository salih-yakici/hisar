"""Portal görünümlerinin bağımlılıkları (M6 K2): gömme oturumu deposu, servis yoklaması. Görünümlerin kiracı işlemi
(`ViewUnit`, `ViewScope`) ortak pakette: `apps.shared.views.ports`."""
from __future__ import annotations

from typing import Protocol

from apps.portal_api.views.embed import EmbedSession


class EmbedSessionStore(Protocol):
    """Gömme oturumları (ADR-020): anahtar belirtecin özeti, ömür = belirteç ömrü."""

    async def put(self, digest: str, session: EmbedSession, ttl_s: int) -> None: ...

    async def get(self, digest: str) -> EmbedSession | None: ...


class ServiceProbe(Protocol):
    """Panel › servis durumu: iç servislerin sağlığı ve indeksleme kuyruğu (yalnızca durum, ayrıntı yok)."""

    async def check(self) -> dict[str, tuple[bool, int | None]]:
        """ad → (çalışıyor mu, kuyruk/sayı varsa)"""
        ...
