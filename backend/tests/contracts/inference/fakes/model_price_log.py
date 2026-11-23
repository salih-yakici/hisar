"""inference sözleşme sahtesi: `FakeModelPriceLog` (paket: `tests/contracts/inference/fakes/__init__.py`)."""
from __future__ import annotations


class FakeModelPriceLog:
    """`ModelPriceLog` (gerçeği `PgModelPriceLog`, model_prices): yalnızca eklenir; güncel = modelin son kaydı,
    geçmiş en yeni önce, sınırlı."""

    def __init__(self) -> None:
        self.rows: list = []

    async def latest(self):
        return {c.model: c for c in self.rows}           # sırayla eklenir: sonuncu kazanır

    async def history(self, model, limit):
        return [c for c in reversed(self.rows) if c.model == model][:limit]

    async def add(self, change):
        self.rows.append(change)
        return change
