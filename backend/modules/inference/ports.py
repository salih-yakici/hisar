"""inference modülünün altyapı portları (ANAYASA §4)."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from modules.inference.contract import ModelCatalog, PriceChange


class ModelPriceLog(Protocol):
    """model_prices (göç 0019): liste fiyatı geçmişi, yalnızca eklenir; hisar_ops okur/yazar."""

    async def latest(self) -> dict[str, PriceChange]: ...

    async def history(self, model: str, limit: int) -> list[PriceChange]: ...

    async def add(self, change: PriceChange) -> PriceChange: ...


@dataclass(frozen=True)
class ReconcileChange:
    action: str                 # created | updated | removed_stale | removed_foreign
    model: str                  # LiteLLM model adı
    model_id: str               # LiteLLM dağıtım kimliği


class ModelDeployments(Protocol):
    """LiteLLM veritabanındaki modeller (ADR-030 eki): yalnızca hisar- kimlikli olanlar yönetilir."""

    async def sync(self, catalog: ModelCatalog, prices: Mapping[str, tuple[float, float]]) -> tuple[int, int, int]:
        """Katalog + güncel fiyattan dağıtım listesini kurup eşitler (yalnızca `hisar-` modeller).
        Döner: (eklenen, güncellenen, silinen)."""
        ...

    async def reconcile(self, catalog: ModelCatalog,
                        prices: Mapping[str, tuple[float, float]]) -> list[ReconcileChange]:
        """LiteLLM model listesi = katalog: katalog dışı her model silinir; değişmeyen yeniden yazılmaz."""
        ...


class ReconcileLog(Protocol):
    """model_reconcile_log (göç 0053): uzlaştırıcının değişiklikleri, yalnızca eklenir."""

    async def record(self, changes: list[ReconcileChange]) -> None: ...


class ModelAccess(Protocol):
    """Kurum takımlarının model izni ve sistem indeksleme anahtarı (LiteLLM; platform tarafı)."""

    async def sync_models(self) -> tuple[int, bool]:
        """Farklı olanları katalogdaki adlara çeker. Döner: (güncellenen takım, indeksleme anahtarı var mı)."""
        ...
