from datetime import date

import pytest

from hisar_core.errors import AppError
from portal_api.domain.usage import (DayUsage, Metrics, by_key, by_model, clean_range, fill_days, previous_range,
                                     total)

D1, D3 = date(2026, 10, 1), date(2026, 10, 3)


def test_range_defaults_and_limits():
    assert clean_range(None, None, date(2026, 10, 30)) == (date(2026, 10, 1), date(2026, 10, 30))
    with pytest.raises(AppError):
        clean_range(D3, D1, D3)
    with pytest.raises(AppError):
        clean_range(date(2025, 1, 1), date(2026, 10, 1), D3)
    assert previous_range(D1, D3) == (date(2026, 9, 28), date(2026, 9, 30))


def test_fill_days_and_totals():
    days = fill_days([DayUsage(D1, Metrics(requests=2, prompt_tokens=10, spend=0.1))], D1, D3)
    assert [d.day.day for d in days] == [1, 2, 3] and days[1].metrics == Metrics()
    assert total(days).requests == 2 and total(days).tokens == 10


def test_by_model_and_key_grouping():
    days = [DayUsage(D1, Metrics(requests=3), {"strong": Metrics(requests=2), "medium": Metrics(requests=1)},
                     {"h1": ("acme/uretim", Metrics(requests=2)), "h2": ("acme/portal-sohbet-ab12", Metrics(requests=1)),
                      "h3": ("acme/silinen", Metrics(requests=4))})]
    assert [u.name for u in by_model(days)] == ["strong", "medium"]
    keys = {u.name: (u.kind, u.metrics.requests) for u in by_key(days, {"h1": "Üretim"}, set())}
    assert keys == {"Üretim": ("customer", 2), "Portal sohbeti": ("portal", 1), "silinen": ("customer", 4)}
