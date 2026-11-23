"""Liste fiyatı yönetimi (ADR-030 eki): operatör konsolundan, geçmişli.

Fiyat model başına (dışarıya görünen ad, ör. hisar-qwen2.5-14b), 1M token, platform para biriminde. Güncel fiyat
konsoldaki son kayıt; kayıt yoksa models.toml'daki başlangıç değeri. Yalnızca kurum modelleri (customer = true)
fiyatlanır; takma ad (ör. hisar-judge) modelinin fiyatını taşır. Değişiklik geçmiş harcamayı etkilemez: LiteLLM
harcamayı çağrı anındaki fiyatla yazar.
"""
from __future__ import annotations

from hisar_core.errors import AppError
from modules.inference.contract import ModelCatalog, ModelPrice, PriceChange

MAX_PRICE = 1_000_000.0          # 1M token başına; yazım hatasını (fazladan sıfır) yakalamak için üst sınır
HISTORY_LIMIT = 50
PRICE_REASON_MIN, PRICE_REASON_MAX = 3, 300


def clean_price(price_in: float, price_out: float, reason: str) -> tuple[float, float, str]:
    for value in (price_in, price_out):
        if not 0 <= value <= MAX_PRICE:
            raise AppError("validation_error", 422, f"Fiyat 0 ile {MAX_PRICE:,.0f} arasında olmalı (1M token)")
    reason = " ".join((reason or "").split())
    if not PRICE_REASON_MIN <= len(reason) <= PRICE_REASON_MAX:
        raise AppError("validation_error", 422, f"Gerekçe {PRICE_REASON_MIN}–{PRICE_REASON_MAX} karakter olmalı")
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
