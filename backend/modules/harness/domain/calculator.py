"""calculate aracı: izin verilen fonksiyonlar, sınırlar ve sonuç biçimi (docs/07 › calculate neden zorunlu).

Modeller tarih aritmetiğinde emin görünerek yanılır; hesap buraya devredilir. İfadeyi değerlendiren kütüphane
(simpleeval) adaptörde (`adapters/simple_eval_calculator.py`); domain yalnızca kuralları taşır (ANAYASA §4).
"""
from __future__ import annotations

import calendar
from datetime import date, timedelta

MAX_EXPRESSION = 300


def _date(text: str) -> date:
    return date.fromisoformat(str(text).strip())


def _add_months(d: str | date, months: int) -> date:
    d = d if isinstance(d, date) else _date(d)
    month_index = d.month - 1 + int(months)
    year, month = d.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def _add_days(d: str | date, days: int) -> date:
    return (d if isinstance(d, date) else _date(d)) + timedelta(days=int(days))


def _days_between(a: str | date, b: str | date) -> int:
    return ((b if isinstance(b, date) else _date(b)) - (a if isinstance(a, date) else _date(a))).days


FUNCTIONS = {
    "tarih": _date, "ay_ekle": _add_months, "gun_ekle": _add_days, "gun_farki": _days_between,
    "yuvarla": round, "abs": abs, "min": min, "max": max,
}

HELP = ("Fonksiyonlar: tarih('2024-03-14'), ay_ekle(tarih, n), gun_ekle(tarih, n), "
        "gun_farki(tarih1, tarih2), yuvarla(x, basamak); + - * / // % ** işleçleri.")


class CalculationError(ValueError):
    pass


def check_expression(expression: str) -> None:
    if not expression or len(expression) > MAX_EXPRESSION:
        raise CalculationError(f"İfade boş veya {MAX_EXPRESSION} karakterden uzun")


def format_result(result: object) -> str:
    if isinstance(result, date):
        return result.isoformat()
    if isinstance(result, float):
        return f"{result:.10g}"
    return str(result)
