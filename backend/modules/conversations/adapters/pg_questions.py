"""Soru konuları (göç 0024, ADR-033): RLS + açık tenant_id (ANAYASA §7.1). Soru metni yalnızca maskeli saklanır."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.conversations.domain.question_insights import new_salt


class PgQuestionInsightRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def setting(self) -> tuple[bool, str | None, str | None, datetime | None]:
        """(açık mı, tuz, değiştiren, ne zaman)."""
        row = (await self._s.execute(text(
            "SELECT enabled, salt, changed_by, changed_at FROM question_insights WHERE tenant_id = :t"),
            {"t": self._t})).first()
        return (bool(row.enabled), row.salt, row.changed_by, row.changed_at) if row else (False, None, None, None)

    async def enabled(self) -> bool:
        return (await self.setting())[0]

    async def set_enabled(self, *, enabled: bool, actor: str) -> None:
        """Kapatınca saklanan sorular ve konular hemen silinir; açınca yeni tuz (eski sayımlarla bağ kurulmaz)."""
        await self._s.execute(text("""
            INSERT INTO question_insights (tenant_id, enabled, salt, changed_by, changed_at)
            VALUES (:t, :e, :salt, :by, now())
            ON CONFLICT (tenant_id) DO UPDATE SET enabled = EXCLUDED.enabled, changed_by = EXCLUDED.changed_by,
              changed_at = now(), salt = CASE WHEN EXCLUDED.enabled AND NOT question_insights.enabled
                                              THEN EXCLUDED.salt ELSE question_insights.salt END"""),
            {"t": self._t, "e": enabled, "salt": new_salt(), "by": actor})
        if not enabled:
            await self._s.execute(text("DELETE FROM assistant_questions WHERE tenant_id = :t"), {"t": self._t})
            await self._s.execute(text("DELETE FROM question_topics WHERE tenant_id = :t"), {"t": self._t})

    async def capture(self, assistant_slug: str, person: str, question: str, *, not_found: bool) -> None:
        await self._s.execute(text("""
            INSERT INTO assistant_questions (tenant_id, assistant_slug, person, question, not_found)
            VALUES (:t, :a, :p, :q, :nf)"""),
            {"t": self._t, "a": assistant_slug[:80], "p": person, "q": question, "nf": not_found})

    async def topics(self, assistant_slug: str) -> tuple[list[dict[str, Any]], datetime | None]:
        result = await self._s.execute(text("""
            SELECT label, questions, people, not_found, computed_at FROM question_topics
             WHERE tenant_id = :t AND assistant_slug = :a ORDER BY rank"""), {"t": self._t, "a": assistant_slug})
        rows = [dict(m) for m in result.mappings()]
        return rows, (rows[0]["computed_at"] if rows else None)

    async def all_topics(self, limit: int = 30) -> list[dict[str, Any]]:
        """Kurumun bütün asistanlarının konuları (Analitik genel bakış): en çok sorulan önce; asistanlar arası
        birleştirme yok (konu asistan başına kümelenir)."""
        rows = await self._s.execute(text("""
            SELECT assistant_slug, label, questions, people, not_found FROM question_topics
             WHERE tenant_id = :t ORDER BY questions DESC, assistant_slug, rank LIMIT :n"""),
            {"t": self._t, "n": limit})
        return [dict(m) for m in rows.mappings()]
