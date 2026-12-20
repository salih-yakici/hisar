"""Fiyat (ADR-030 eki): liste fiyatı, 1M token, platform para biriminde; operatör konsolundan, geçmişli."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from modules.inference.contract.catalog import ModelKind


@dataclass(frozen=True)
class PriceChange:
    model: str
    price_in: float
    price_out: float
    currency: str
    changed_by: str
    reason: str
    changed_at: datetime


@dataclass(frozen=True)
class ModelPrice:
    model: str
    kind: ModelKind
    aliases: tuple[str, ...]           # aynı fiyatı taşıyan diğer adlar (ör. hisar-judge)
    price_in: float
    price_out: float
    initial_in: float                  # models.toml başlangıç değeri
    initial_out: float
    last_change: PriceChange | None    # None → hiç değiştirilmedi, models.toml fiyatı geçerli


class Pricing(Protocol):
    """Operatör konsolunun fiyat yüzeyi (ops-api). Değişiklik LiteLLM'e anında yazılır."""

    @property
    def currency(self) -> str: ...

    async def prices(self) -> list[ModelPrice]: ...

    async def history(self, model: str) -> list[PriceChange]:
        """Fiyatlanan model değilse AppError(not_found)."""
        ...

    async def set_price(self, model: str, price_in: float, price_out: float, reason: str,
                        actor: str) -> ModelPrice: ...

    async def sync(self) -> tuple[int, int, int]:
        """LiteLLM model listesini katalog + güncel fiyata eşitler: (eklenen, güncellenen, silinen)."""
        ...
