"""`ModelPriceLog`'un Postgres uygulaması (göç 0019): hisar_ops okur ve ekler; güncelleme / silme yetkisi yok."""
from __future__ import annotations

from typing import Any

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncEngine

from modules.inference.contract import PriceChange


class PgModelPriceLog:
    """model_prices (göç 0019): hisar_ops okur ve ekler; güncelleme/silme yetkisi kimsede yok."""

    def __init__(self, ops_engine: AsyncEngine) -> None:
        self._engine = ops_engine

    async def latest(self) -> dict[str, PriceChange]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(text(f"""
                SELECT DISTINCT ON (model) {_PRICE_COLUMNS} FROM model_prices
                 ORDER BY model, created_at DESC, id DESC"""))
            return {r.model: _price(r) for r in rows}

    async def history(self, model: str, limit: int) -> list[PriceChange]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(text(f"""
                SELECT {_PRICE_COLUMNS} FROM model_prices WHERE model = :m
                 ORDER BY created_at DESC, id DESC LIMIT :n"""), {"m": model, "n": limit})
            return [_price(r) for r in rows]

    async def add(self, change: PriceChange) -> PriceChange:
        async with self._engine.begin() as conn:
            row = (await conn.execute(text(f"""
                INSERT INTO model_prices (model, price_in, price_out, currency, changed_by, reason)
                VALUES (:model, :price_in, :price_out, :currency, :changed_by, :reason)
                RETURNING {_PRICE_COLUMNS}"""), {
                "model": change.model, "price_in": change.price_in, "price_out": change.price_out,
                "currency": change.currency, "changed_by": change.changed_by, "reason": change.reason})).one()
            return _price(row)


_PRICE_COLUMNS = "model, price_in, price_out, currency, changed_by, reason, created_at"


def _price(r: Row[Any]) -> PriceChange:
    return PriceChange(r.model, float(r.price_in), float(r.price_out), r.currency, r.changed_by, r.reason,
                       r.created_at)
