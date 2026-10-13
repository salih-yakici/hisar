"""Liste fiyatı yönetimi (ADR-030 eki): operatör konsolundan, geçmişli.

Fiyat model başına (dışarıya görünen ad, ör. hisar-qwen2.5-14b), 1M token, platform para biriminde. Güncel fiyat
konsoldaki son kayıt; kayıt yoksa models.toml'daki başlangıç değeri. Yalnızca kurum modelleri (customer = true)
fiyatlanır; takma ad (ör. hisar-judge) modelinin fiyatını taşır. Değişiklik geçmiş harcamayı etkilemez: LiteLLM
harcamayı çağrı anındaki fiyatla yazar.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from hisar_core.errors import AppError
from hisar_core.models import ModelCatalog

MAX_PRICE = 1_000_000.0          # 1M token başına; yazım hatasını (fazladan sıfır) yakalamak için üst sınır
HISTORY_LIMIT = 50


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
    kind: str
    aliases: tuple[str, ...]           # aynı fiyatı taşıyan diğer adlar (ör. hisar-judge)
    price_in: float
    price_out: float
    initial_in: float                  # models.toml başlangıç değeri
    initial_out: float
    last_change: PriceChange | None    # None → hiç değiştirilmedi, models.toml fiyatı geçerli


def clean_price(price_in: float, price_out: float, reason: str) -> tuple[float, float, str]:
    for value in (price_in, price_out):
        if not 0 <= value <= MAX_PRICE:
            raise AppError("validation_error", 422, f"Fiyat 0 ile {MAX_PRICE:,.0f} arasında olmalı (1M token)")
    reason = " ".join((reason or "").split())
    if not 3 <= len(reason) <= 300:
        raise AppError("validation_error", 422, "Gerekçe 3–300 karakter olmalı")
    return round(price_in, 4), round(price_out, 4), reason


def priced_models(cat: ModelCatalog, latest: dict[str, PriceChange]) -> list[ModelPrice]:
    out = []
    for m in cat.models.values():
        if not m.customer:
            continue
        change = latest.get(m.name)
        aliases = tuple(a for role, a in cat.aliases.items() if cat.roles[role] is m)
        out.append(ModelPrice(m.name, m.kind, aliases,
                              change.price_in if change else m.price_in, change.price_out if change else m.price_out,
                              m.price_in, m.price_out, change))
    return out


def price_map(prices: list[ModelPrice]) -> dict[str, tuple[float, float]]:
    return {p.model: (p.price_in, p.price_out) for p in prices}


def require_priced(cat: ModelCatalog, model: str) -> None:
    if not any(m.customer and m.name == model for m in cat.models.values()):
        raise AppError("not_found", 404, "Fiyatlanan bir model değil")
