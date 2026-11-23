"""Soru konuları deposu (göç 0024, ADR-033): kurum kurum, RLS bağlamında. Benzerlik pgvector'de (kosinüs)."""
from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import affected, tenant_session


class PgQuestionStore:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def enabled(self) -> bool:
        row = (await self._s.execute(text("SELECT enabled FROM question_insights WHERE tenant_id = :t"),
                                     {"t": self._t})).first()
        return bool(row and row.enabled)

    async def purge(self, older_than: timedelta) -> int:
        return await affected(self._s, text(
            "DELETE FROM assistant_questions WHERE tenant_id = :t AND created_at < now() - CAST(:ttl AS interval)"),
            {"t": self._t, "ttl": older_than})

    async def unembedded(self, limit: int) -> list[tuple[UUID, str]]:
        rows = await self._s.execute(text("""
            SELECT id, question FROM assistant_questions WHERE tenant_id = :t AND embedding IS NULL
             ORDER BY created_at LIMIT :n"""), {"t": self._t, "n": limit})
        return [(r.id, r.question) for r in rows]

    async def set_embedding(self, question_id: UUID, vector: list[float]) -> None:
        await self._s.execute(text(
            "UPDATE assistant_questions SET embedding = CAST(:v AS vector) WHERE tenant_id = :t AND id = :i"),
            {"t": self._t, "i": question_id, "v": "[" + ",".join(f"{x:.6f}" for x in vector) + "]"})

    async def assistants(self) -> list[str]:
        rows = await self._s.execute(text(
            "SELECT DISTINCT assistant_slug FROM assistant_questions WHERE tenant_id = :t AND embedding IS NOT NULL"),
            {"t": self._t})
        return [r.assistant_slug for r in rows]

    async def recent(self, slug: str, limit: int) -> list[dict[str, Any]]:
        rows = await self._s.execute(text("""
            SELECT id, person, question, not_found FROM assistant_questions
             WHERE tenant_id = :t AND assistant_slug = :a AND embedding IS NOT NULL
             ORDER BY created_at DESC LIMIT :n"""), {"t": self._t, "a": slug, "n": limit})
        return [dict(m) for m in rows.mappings()]

    async def neighbours(self, slug: str, question_id: UUID, max_distance: float, limit: int) -> list[UUID]:
        """Kosinüs uzaklığı (pgvector `<=>`) eşiğin altındaki sorular; kendisi dahil."""
        rows = await self._s.execute(text("""
            SELECT q.id FROM assistant_questions q,
                   (SELECT embedding FROM assistant_questions WHERE tenant_id = :t AND id = :i) seed
             WHERE q.tenant_id = :t AND q.assistant_slug = :a AND q.embedding IS NOT NULL
               AND (q.embedding <=> seed.embedding) <= :d
             ORDER BY q.embedding <=> seed.embedding LIMIT :n"""),
            {"t": self._t, "a": slug, "i": question_id, "d": max_distance, "n": limit})
        return [r.id for r in rows]

    async def replace_topics(self, slug: str, topics: list[dict[str, Any]]) -> None:
        await self._s.execute(text("DELETE FROM question_topics WHERE tenant_id = :t AND assistant_slug = :a"),
                              {"t": self._t, "a": slug})
        for rank, t in enumerate(topics):
            await self._s.execute(text("""
                INSERT INTO question_topics (tenant_id, assistant_slug, rank, label, questions, people, not_found)
                VALUES (:t, :a, :r, :l, :q, :p, :nf)"""),
                {"t": self._t, "a": slug, "r": rank, "l": t["label"][:200], "q": t["questions"], "p": t["people"],
                 "nf": t["not_found"]})


class PgQuestionScope:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    @asynccontextmanager
    async def __call__(self, tenant_id: UUID) -> AsyncGenerator[PgQuestionStore]:
        async with tenant_session(self._sessions, tenant_id) as s:
            yield PgQuestionStore(s, tenant_id)
