"""inference modülünün altyapı portları (ANAYASA §4)."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from modules.inference.contract import ModelCatalog, PriceChange


class ModelPriceLog(Protocol):
    """model_prices (göç 0019): liste fiyatı geçmişi, yalnızca eklenir; hisar_ops okur/yazar."""

    async def latest(self) -> dict[str, PriceChange]: ...

    async def history(self, model: str, limit: int) -> list[PriceChange]: ...

    async def add(self, change: PriceChange) -> PriceChange: ...


class ModelDeployments(Protocol):
    """LiteLLM veritabanındaki modeller (ADR-030 eki): yalnızca hisar- kimlikli olanlar yönetilir."""

    async def sync(self, catalog: ModelCatalog, prices: Mapping[str, tuple[float, float]]) -> tuple[int, int, int]:
        """Katalog + güncel fiyattan dağıtım listesini kurup eşitler. Döner: (eklenen, güncellenen, silinen)."""
        ...
