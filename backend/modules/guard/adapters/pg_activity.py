"""Koruma etkinliği günlük toplamı (göç 0115): `INSERT … ON CONFLICT … DO UPDATE`. RLS + açık tenant_id (§7.1).
Yalnızca etiket saklanır; kural değeri ve konu metni yazılmaz (ADR-019 madde 5)."""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from datetime import date
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.guard.ports import ActivityCount, ActivityKey

_KEY = "day, profile_id, source, side, rule_kind, rule, outcome"


class PgActivityRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def add(self, keys: Sequence[ActivityKey]) -> None:
        # Aynı komutta aynı anahtar iki kez güncellenemez (ON CONFLICT): önce toplanır
        counts = Counter(keys)
        if not counts:
            return
        await self._s.execute(text(f"""
            INSERT INTO guard_activity (tenant_id, {_KEY}, count)
            VALUES (:t, :day, :profile_id, :source, :side, :rule_kind, :rule, :outcome, :count)
            ON CONFLICT (tenant_id, {_KEY}) DO UPDATE SET count = guard_activity.count + EXCLUDED.count"""),
            [{"t": self._t, "day": k.day, "profile_id": k.profile_id, "source": k.source, "side": k.side,
              "rule_kind": k.rule_kind, "rule": k.rule, "outcome": k.outcome, "count": n} for k, n in counts.items()])

    async def since(self, day: date) -> list[ActivityCount]:
        rows = await self._s.execute(text(f"SELECT {_KEY}, count AS n FROM guard_activity "
                                          f"WHERE tenant_id = :t AND day >= :d ORDER BY {_KEY}"),
                                     {"t": self._t, "d": day})
        return [ActivityCount(ActivityKey(r.day, r.profile_id, r.source, r.side, r.rule_kind, r.rule, r.outcome),
                              r.n) for r in rows]
