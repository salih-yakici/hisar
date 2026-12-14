"""Koruma (yargıç) modeli seçimi (göç 0115, `guard_model_changes`; ANAYASA §7.5 istisnası): platform kapsamlı,
kiracısız, yalnızca eklenir — geçerli seçim son satır. Yazan ops konsolu (`hisar_ops`), uygulama rolü yalnızca okur."""
from __future__ import annotations

from typing import Any

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.guard.ports import ModelChange

_COLS = "judge_model, changed_at, changed_by"


def _record(r: Row[Any]) -> ModelChange:
    return ModelChange(r.judge_model, r.changed_at, r.changed_by)


class PgModelChanges:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def latest(self) -> ModelChange | None:
        row = (await self._s.execute(text(f"SELECT {_COLS} FROM guard_model_changes ORDER BY id DESC LIMIT 1"))).first()
        return _record(row) if row else None

    async def recent(self, limit: int) -> list[ModelChange]:
        rows = await self._s.execute(text(f"SELECT {_COLS} FROM guard_model_changes ORDER BY id DESC LIMIT :n"),
                                     {"n": limit})
        return [_record(r) for r in rows]

    async def record(self, judge_model: str | None, changed_by: str) -> ModelChange:
        return _record((await self._s.execute(text(f"""
            INSERT INTO guard_model_changes (judge_model, changed_by) VALUES (:m, :by) RETURNING {_COLS}"""),
            {"m": judge_model, "by": changed_by})).one())
