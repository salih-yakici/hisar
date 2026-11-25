"""Sohbet geri bildirimi (göç 0026, ADR-036): RLS + açık tenant_id (ANAYASA §7.1). Kullanıcının kendi geri bildirimi
`user_id` ile süzülür; yönetici tarafı yalnızca sayılar ve paylaşılmış (maskeli) adaylar."""
from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from hisar_core.json_values import is_array
from modules.conversations.contract import (
    PORTAL_ASSISTANT,
    Candidate,
    Feedback,
    FeedbackInput,
    Satisfaction,
    Target,
    TargetKind,
)
from modules.studio.contract import GENERAL_SLUG


def _sources(raw: Any) -> list[Any]:
    """JSONB dizisi: sürücüden liste gelir; metin gelirse çözülür."""
    return raw if is_array(raw) else json.loads(raw or "[]")


DOCUMENT_SLUG = PORTAL_ASSISTANT.removeprefix("assistant:")
# Geri bildirimin koşu özetindeki slug'ı (ADR-038): asistan → slug (studio'dan, çağıranın işleminde; M5 — asistan
# tablosuna JOIN yok, B1), koleksiyon → doküman asistanı, yoksa genel
_BUILTIN_SCOPE = {DOCUMENT_SLUG: "f.assistant_id IS NULL AND f.collection_id IS NOT NULL",
                  GENERAL_SLUG: "f.assistant_id IS NULL AND f.collection_id IS NULL"}


def _slug_of(assistant_id: UUID | None, *, in_collection: bool, slugs: Mapping[UUID, str]) -> str:
    return (slugs.get(assistant_id) if assistant_id else None) or (DOCUMENT_SLUG if in_collection else GENERAL_SLUG)


def _scope(slug: str, assistant_id: UUID | None) -> str:
    """Bir asistanın (ya da yerleşik asistanın) geri bildirim süzgeci."""
    return "f.assistant_id = :a" if assistant_id is not None else _BUILTIN_SCOPE.get(slug, "FALSE")


class PgFeedbackRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def target_ids(self) -> tuple[set[UUID], set[UUID]]:
        """Tutarlılık göstergesi (HS): geri bildirimlerin işaret ettiği (asistan, koleksiyon) kimlikleri."""
        rows = (await self._s.execute(text(
            "SELECT DISTINCT assistant_id, collection_id FROM message_feedback WHERE tenant_id = :t"),
            {"t": self._t})).all()
        return {r.assistant_id for r in rows if r.assistant_id}, {r.collection_id for r in rows if r.collection_id}

    async def upsert(self, user_id: UUID, conversation_id: UUID, seq: int, target: Target, fb: FeedbackInput,
                     question: str | None, answer: str | None, sources: list[dict[str, Any]]) -> None:
        """Paylaşım kapatılırsa içerik silinir ve aday düşer; değerlendirme setine alınmış aday 'accepted' kalır."""
        await self._s.execute(text("""
            INSERT INTO message_feedback (tenant_id, conversation_id, seq, user_id, assistant_id, collection_id,
                                          rating, reason, note, shared, shared_question, shared_answer,
                                          shared_sources, candidate_status)
            VALUES (:t, :c, :seq, :u, :a, :col, :rating, :reason, :note, :shared, :q, :ans,
                    CAST(:src AS jsonb), CASE WHEN :shared THEN 'pending' ELSE 'none' END)
            ON CONFLICT (tenant_id, conversation_id, seq, user_id) DO UPDATE SET
              rating = EXCLUDED.rating, reason = EXCLUDED.reason, note = EXCLUDED.note, shared = EXCLUDED.shared,
              shared_question = EXCLUDED.shared_question, shared_answer = EXCLUDED.shared_answer,
              shared_sources = EXCLUDED.shared_sources,
              candidate_status = CASE WHEN NOT EXCLUDED.shared THEN 'none'
                                      WHEN message_feedback.candidate_status IN ('accepted', 'dismissed')
                                      THEN message_feedback.candidate_status ELSE 'pending' END,
              updated_at = now()"""), {
            "t": self._t, "c": conversation_id, "seq": seq, "u": user_id,
            "a": target.id if target.kind == TargetKind.ASSISTANT else None,
            "col": target.id if target.kind == TargetKind.COLLECTION else None,
            "rating": fb.rating, "reason": fb.reason, "note": fb.note, "shared": fb.share,
            "q": question, "ans": answer, "src": json.dumps(sources if fb.share else [], ensure_ascii=False)})

    async def delete(self, user_id: UUID, conversation_id: UUID, seq: int) -> bool:
        result = await affected(self._s, text("""
            DELETE FROM message_feedback
             WHERE tenant_id = :t AND user_id = :u AND conversation_id = :c AND seq = :seq"""),
            {"t": self._t, "u": user_id, "c": conversation_id, "seq": seq})
        return bool(result)

    async def for_conversation(self, user_id: UUID, conversation_id: UUID) -> dict[int, Feedback]:
        rows = await self._s.execute(text("""
            SELECT seq, rating, reason, note, shared, created_at FROM message_feedback
             WHERE tenant_id = :t AND user_id = :u AND conversation_id = :c"""),
            {"t": self._t, "u": user_id, "c": conversation_id})
        return {r.seq: Feedback(r.seq, r.rating, r.reason, r.note, r.shared, r.created_at) for r in rows}

    async def counts_by_slug(self, start: datetime, end: datetime,
                             slugs: Mapping[UUID, str]) -> dict[str, tuple[int, int]]:
        """Asistan slug'ı → (👍, 👎). Hedef eşlemesi (ADR-038): asistan → slug'ı (`slugs`: asistan kimliği → kısa ad),
        koleksiyon sohbeti → yerleşik doküman asistanı, ikisi de yok → genel asistan. Koşu özetiyle aynı."""
        rows = await self._s.execute(text("""
            SELECT f.assistant_id, f.collection_id IS NOT NULL AS in_collection,
                   count(*) FILTER (WHERE f.rating = 1) AS liked, count(*) FILTER (WHERE f.rating = -1) AS disliked
              FROM message_feedback f
             WHERE f.tenant_id = :t AND f.created_at >= :s AND f.created_at < :e
             GROUP BY 1, 2"""), {"t": self._t, "s": start, "e": end})
        out: dict[str, tuple[int, int]] = {}
        for r in rows:
            slug = _slug_of(r.assistant_id, in_collection=r.in_collection, slugs=slugs)
            up, down = out.get(slug, (0, 0))
            out[slug] = (up + int(r.liked), down + int(r.disliked))
        return out

    async def ratings_daily(self, slug: str, start: datetime, end: datetime, assistant_id: UUID | None = None, *,
                            timezone: str) -> list[tuple[date, int, int]]:
        """Bir asistanın günlük 👍 / 👎 sayıları: `assistant_id` kurum asistanı, yoksa `slug` yerleşik asistan. Gün
        kurumun diliminde (BK D3)."""
        rows = await self._s.execute(text(f"""
            SELECT (f.created_at AT TIME ZONE :tz)::date AS day, count(*) FILTER (WHERE f.rating = 1) AS up,
                   count(*) FILTER (WHERE f.rating = -1) AS down
              FROM message_feedback f
             WHERE f.tenant_id = :t AND f.created_at >= :s AND f.created_at < :e AND {_scope(slug, assistant_id)}
             GROUP BY 1 ORDER BY 1"""),
            {"t": self._t, "s": start, "e": end, "a": assistant_id, "tz": timezone})
        return [(r.day, int(r.up), int(r.down)) for r in rows]

    async def satisfaction_by_slug(self, slug: str, start: datetime, end: datetime) -> Satisfaction:
        """Yerleşik asistanın (genel, doküman) memnuniyeti; kurum asistanında `satisfaction` (aday sayısıyla)."""
        rows = (await self._s.execute(text(f"""
            SELECT f.rating, f.reason, count(*) AS n
              FROM message_feedback f
             WHERE f.tenant_id = :t AND f.created_at >= :s AND f.created_at < :e AND {_scope(slug, None)}
             GROUP BY 1, 2"""), {"t": self._t, "s": start, "e": end})).all()
        reasons = {r.reason: r.n for r in rows if r.rating == -1 and r.reason}
        return Satisfaction(sum(r.n for r in rows if r.rating == 1), sum(r.n for r in rows if r.rating == -1),
                            reasons, 0)

    async def pending_candidates(self) -> int:
        """Kurumun bütün asistanlarında bekleyen değerlendirme adayı (Panel özeti)."""
        return (await self._s.execute(text(
            "SELECT count(*) FROM message_feedback WHERE tenant_id = :t AND candidate_status = 'pending'"),
            {"t": self._t})).scalar_one()

    async def satisfaction(self, assistant_id: UUID, start: datetime, end: datetime) -> Satisfaction:
        """Yalnızca sayılar (kim, ne sordu yok)."""
        rows = (await self._s.execute(text("""
            SELECT rating, reason, count(*) AS n FROM message_feedback
             WHERE tenant_id = :t AND assistant_id = :a AND created_at >= :s AND created_at < :e
             GROUP BY rating, reason"""), {"t": self._t, "a": assistant_id, "s": start, "e": end})).all()
        pending = (await self._s.execute(text("""
            SELECT count(*) FROM message_feedback
             WHERE tenant_id = :t AND assistant_id = :a AND candidate_status = 'pending'"""),
            {"t": self._t, "a": assistant_id})).scalar_one()
        up = sum(r.n for r in rows if r.rating == 1)
        down = sum(r.n for r in rows if r.rating == -1)
        reasons = {r.reason: r.n for r in rows if r.rating == -1 and r.reason}
        return Satisfaction(up, down, reasons, pending)

    async def candidates(self, assistant_id: UUID, limit: int) -> list[Candidate]:
        rows = await self._s.execute(text("""
            SELECT id, rating, reason, note, shared_question, shared_answer, shared_sources, candidate_status,
                   created_at
              FROM message_feedback
             WHERE tenant_id = :t AND assistant_id = :a AND candidate_status = 'pending'
             ORDER BY rating, created_at DESC LIMIT :n"""), {"t": self._t, "a": assistant_id, "n": limit})
        return [Candidate(r.id, r.rating, r.reason, r.note, r.shared_question or "", r.shared_answer or "",
                          _sources(r.shared_sources), r.candidate_status, r.created_at) for r in rows]

    async def candidate(self, candidate_id: UUID, *, lock: bool = False) -> tuple[UUID | None, Candidate] | None:
        """(asistan, aday) — yalnızca paylaşılmış olanlar."""
        row = (await self._s.execute(text(f"""
            SELECT id, assistant_id, rating, reason, note, shared_question, shared_answer, shared_sources,
                   candidate_status, created_at
              FROM message_feedback
             WHERE tenant_id = :t AND id = :id AND shared {"FOR UPDATE" if lock else ""}"""),
            {"t": self._t, "id": candidate_id})).first()
        if row is None:
            return None
        return row.assistant_id, Candidate(row.id, row.rating, row.reason, row.note, row.shared_question or "",
                                           row.shared_answer or "", _sources(row.shared_sources),
                                           row.candidate_status, row.created_at)

    async def set_candidate_status(self, candidate_id: UUID, status: str) -> None:
        await self._s.execute(text("""
            UPDATE message_feedback SET candidate_status = :st, updated_at = now()
             WHERE tenant_id = :t AND id = :id"""), {"t": self._t, "id": candidate_id, "st": status})
