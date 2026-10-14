"""`ReconcileLog`'un Postgres uygulaması (göç 0053): yalnızca eklenir; kiracısız (model listesi platformundur)."""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from modules.inference.ports import ReconcileChange


class PgReconcileLog:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def record(self, changes: list[ReconcileChange]) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(text("INSERT INTO model_reconcile_log (action, model, model_id) VALUES (:a, :m, :i)"),
                               [{"a": c.action, "m": c.model[:200], "i": c.model_id[:200]} for c in changes])
