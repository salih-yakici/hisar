"""Kurum fiyatı (ADR-030): kurum fiyatı = liste fiyatı (models.toml) × kurum çarpanı.

LiteLLM harcamayı ve takım bütçesini LİSTE biriminde tutar; kurum ise kendi fiyatıyla görür ve öder. Çarpan tek
sayı olduğu için çevrim birebir: kurumun aylık bütçesi B ise LiteLLM'e B / çarpan yazılır, LiteLLM tam kurumun
ödeyeceği tutarda keser. Para birimi platformda tek (models.toml [pricing].currency).
"""
from __future__ import annotations

from dataclasses import dataclass

from hisar_core.errors import AppError

MAX_FACTOR = 10.0
MAX_BUDGET = 1_000_000_000.0
# LiteLLM bütçe dönemi: takvim ayı (ayın 1'inde 00:00 UTC sıfırlanır; ölçüldü 2026-10-06)
BUDGET_DURATION = "1mo"


@dataclass(frozen=True)
class Billing:
    price_factor: float = 1.0
    monthly_budget: float | None = None        # kurumun ödediği birimde; None = sınırsız

    def to_customer(self, list_amount: float) -> float:
        return list_amount * self.price_factor

    def to_list(self, customer_amount: float | None) -> float | None:
        return None if customer_amount is None else customer_amount / self.price_factor

    @property
    def discount_percent(self) -> float:
        return round((1 - self.price_factor) * 100, 2)


def clean_billing(price_factor: float, monthly_budget: float | None) -> Billing:
    if not 0 < price_factor <= MAX_FACTOR:
        raise AppError("validation_error", 422, f"Fiyat çarpanı 0'dan büyük, en çok {MAX_FACTOR:g} olmalı")
    if monthly_budget is not None and not 0 <= monthly_budget <= MAX_BUDGET:
        raise AppError("validation_error", 422, "Aylık bütçe 0 ya da pozitif olmalı")
    return Billing(round(price_factor, 4), None if monthly_budget is None else round(monthly_budget, 2))
