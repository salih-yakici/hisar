"""Sohbet geri bildirimi (göç 0026, ADR-036): RLS + açık tenant_id (ANAYASA §7.1). Kullanıcının kendi geri bildirimi
`user_id` ile süzülür; yönetici tarafı yalnızca sayılar ve paylaşılmış (maskeli) adaylar."""
from __future__ import annotations

import json
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from portal_api.domain.chat import PORTAL_ASSISTANT
from portal_api.domain.conversation import Target
from portal_api.domain.feedback import Candidate, Feedback, FeedbackInput, Satisfaction
from portal_api.domain.general_assistant import GENERAL_SLUG


def _sources(raw) -> list[dict]:
    return raw if isinstance(raw, list) else json.loads(raw or "[]")


DOCUMENT_SLUG = PORTAL_ASSISTANT.removeprefix("assistant:")
# Geri bildirimin koşu özetindeki slug'ı (ADR-038): asistan → slug, koleksiyon → doküman asistanı, yoksa genel
_SLUG = "coalesce(a.slug, CASE WHEN f.collection_id IS NOT NULL THEN :doc ELSE :general END)"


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
                     question: str | None, answer: str | None, sources: list[dict]) -> None:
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
            "a": target.id if target.kind == "assistant" else None,
            "col": target.id if target.kind == "collection" else None,
            "rating": fb.rating, "reason": fb.reason, "note": fb.note, "shared": fb.share,
            "q": question, "ans": answer, "src": json.dumps(sources if fb.share else [], ensure_ascii=False)})

    async def delete(self, user_id: UUID, conversation_id: UUID, seq: int) -> bool:
        result = await self._s.execute(text("""
            DELETE FROM message_feedback
             WHERE tenant_id = :t AND user_id = :u AND conversation_id = :c AND seq = :seq"""),
            {"t": self._t, "u": user_id, "c": conversation_id, "seq": seq})
        return bool(result.rowcount)

    async def for_conversation(self, user_id: UUID, conversation_id: UUID) -> dict[int, Feedback]:
        rows = await self._s.execute(text("""
            SELECT seq, rating, reason, note, shared, created_at FROM message_feedback
             WHERE tenant_id = :t AND user_id = :u AND conversation_id = :c"""),
            {"t": self._t, "u": user_id, "c": conversation_id})
        return {r.seq: Feedback(r.seq, r.rating, r.reason, r.note, r.shared, r.created_at) for r in rows}

    async def counts_by_slug(self, start: datetime, end: datetime) -> dict[str, tuple[int, int]]:
        """Asistan slug'ı → (👍, 👎). Hedef eşlemesi (ADR-038): asistan → slug'ı, koleksiyon sohbeti → yerleşik
        doküman asistanı, ikisi de yok → genel asistan. Koşu özetindeki slug'larla aynı."""
        rows = await self._s.execute(text("""
            SELECT coalesce(a.slug, CASE WHEN f.collection_id IS NOT NULL THEN :doc ELSE :general END) AS slug,
                   count(*) FILTER (WHERE f.rating = 1) AS liked, count(*) FILTER (WHERE f.rating = -1) AS disliked
              FROM message_feedback f
              LEFT JOIN assistants a ON a.tenant_id = f.tenant_id AND a.id = f.assistant_id
             WHERE f.tenant_id = :t AND f.created_at >= :s AND f.created_at < :e
             GROUP BY 1"""),
            {"t": self._t, "s": start, "e": end, "doc": DOCUMENT_SLUG, "general": GENERAL_SLUG})
        return {r.slug: (int(r.liked), int(r.disliked)) for r in rows}

    async def ratings_daily(self, slug: str, start: datetime, end: datetime) -> list[tuple[date, int, int]]:
        """Bir asistanın (slug eşlemesiyle) günlük 👍 / 👎 sayıları."""
        rows = await self._s.execute(text(f"""
            SELECT (f.created_at AT TIME ZONE 'UTC')::date AS day, count(*) FILTER (WHERE f.rating = 1) AS up,
                   count(*) FILTER (WHERE f.rating = -1) AS down
              FROM message_feedback f
              LEFT JOIN assistants a ON a.tenant_id = f.tenant_id AND a.id = f.assistant_id
             WHERE f.tenant_id = :t AND f.created_at >= :s AND f.created_at < :e AND {_SLUG} = :slug
             GROUP BY 1 ORDER BY 1"""), self._slug_params(slug, start, end))
        return [(r.day, int(r.up), int(r.down)) for r in rows]

    async def satisfaction_by_slug(self, slug: str, start: datetime, end: datetime) -> Satisfaction:
        """Yerleşik asistanlar dahil (genel, doküman) memnuniyet; aday yalnızca kurum asistanında olur."""
        rows = (await self._s.execute(text(f"""
            SELECT f.rating, f.reason, count(*) AS n
              FROM message_feedback f
              LEFT JOIN assistants a ON a.tenant_id = f.tenant_id AND a.id = f.assistant_id
             WHERE f.tenant_id = :t AND f.created_at >= :s AND f.created_at < :e AND {_SLUG} = :slug
             GROUP BY 1, 2"""), self._slug_params(slug, start, end))).all()
        reasons = {r.reason: r.n for r in rows if r.rating == -1 and r.reason}
        return Satisfaction(sum(r.n for r in rows if r.rating == 1), sum(r.n for r in rows if r.rating == -1),
                            reasons, 0)

    async def pending_candidates(self) -> int:
        """Kurumun bütün asistanlarında bekleyen değerlendirme adayı (Panel özeti)."""
        return (await self._s.execute(text(
            "SELECT count(*) FROM message_feedback WHERE tenant_id = :t AND candidate_status = 'pending'"),
            {"t": self._t})).scalar_one()

    def _slug_params(self, slug: str, start: datetime, end: datetime) -> dict:
        return {"t": self._t, "s": start, "e": end, "slug": slug, "doc": DOCUMENT_SLUG, "general": GENERAL_SLUG}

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
