"""Sesli görüşme kaydının Postgres uygulaması (göç 0091, 0092; SES S6, S6b): üst veri, konuşma ölçüleri ve turlar
(denetim izi) aynı transaction'da; RLS + açık tenant_id. Saklama süresi dolunca turlar ve analiz metni silinir."""
from __future__ import annotations

import json
from collections.abc import Callable
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.jobs import Job, Jobs
from hisar_core.json_values import is_object
from modules.voice.domain.call_analysis import CallAnalysis
from modules.voice.domain.calls import CallSummary, Turn
from modules.voice.ports import PendingAnalysis


class PgCallLog:
    def __init__(self, sessions: async_sessionmaker[AsyncSession],
                 jobs: Callable[[AsyncSession], Jobs] | None = None) -> None:
        """`jobs`: oturuma bağlı kuyruk (DbosJobs); analiz kuyruğa yalnızca kayıtla aynı transaction'da girer."""
        self._sessions, self._jobs = sessions, jobs

    async def record(self, tenant_id: UUID, actor: str, call: CallSummary, call_id: UUID | None = None,
                     status: str = "none", key_sealed: str | None = None, job: Job | None = None) -> UUID:
        jobs = self._jobs
        if job is not None and jobs is None:
            raise RuntimeError("PgCallLog: kuyruk bağlanmadı")
        async with tenant_session(self._sessions, tenant_id) as s:
            saved: UUID = (await s.execute(text("""
                INSERT INTO voice_calls (tenant_id, id, assistant, actor, duration_s, turns, stt_avg_ms, stt_max_ms,
                                         llm_avg_ms, llm_max_ms, tts_avg_ms, tts_max_ms, end_reason, errors,
                                         user_talk_s, bot_talk_s, interruptions, latency_avg_ms, latency_p95_ms,
                                         checklist, analysis_status, key_sealed, stt_total_ms, llm_total_ms,
                                         tts_total_ms, latency_parts)
                VALUES (:t, :id, :a, :actor, :d, :turns, :sa, :sm, :la, :lm, :ta, :tm, :reason, :errors,
                        :ut, :bt, :intr, :lat, :p95, CAST(:checks AS jsonb), :status, :key, :st, :lt, :tt,
                        CAST(:parts AS jsonb))
                RETURNING id"""),
                {"t": tenant_id, "id": call_id or uuid4(), "a": call.assistant, "actor": actor,
                 "d": call.duration_s, "turns": call.turns, "sa": call.stt[0], "sm": call.stt[1],
                 "la": call.llm[0], "lm": call.llm[1], "ta": call.tts[0], "tm": call.tts[1],
                 "reason": call.end_reason, "errors": list(call.errors), "ut": call.user_talk_s,
                 "bt": call.bot_talk_s, "intr": call.interruptions, "lat": call.latency[0], "p95": call.latency[1],
                 "checks": json.dumps([{"item": c} for c in call.checklist], ensure_ascii=False)
                 if call.checklist else None, "status": status, "key": key_sealed,
                 "st": call.totals[0], "lt": call.totals[1], "tt": call.totals[2],
                 "parts": json.dumps(call.latency_parts) if call.latency_parts else None})).scalar_one()
            if call.transcript:
                await s.execute(text("""
                    INSERT INTO voice_call_turns (tenant_id, call_id, seq, role, text, at_ms, interrupted)
                    VALUES (:t, :c, :seq, :role, :text, :at, :intr)"""),
                    [{"t": tenant_id, "c": saved, "seq": i, "role": turn.role, "text": turn.text, "at": turn.at_ms,
                      "intr": turn.interrupted} for i, turn in enumerate(call.transcript)])
            if job is not None and jobs is not None:
                await jobs(s).enqueue(job)
        return saved

    async def pending(self, tenant_id: UUID, call_id: UUID) -> PendingAnalysis | None:
        async with tenant_session(self._sessions, tenant_id) as s:
            row = (await s.execute(text("""
                SELECT analysis_status, key_sealed, checklist FROM voice_calls
                 WHERE tenant_id = :t AND id = :c AND transcript_purged_at IS NULL"""),
                {"t": tenant_id, "c": call_id})).one_or_none()
            if row is None or row.analysis_status != "pending":
                return None
            turns = (await s.execute(text("""
                SELECT role, text, at_ms, interrupted FROM voice_call_turns
                 WHERE tenant_id = :t AND call_id = :c ORDER BY seq"""), {"t": tenant_id, "c": call_id})).all()
        checklist = tuple(str(c.get("item")) for c in (row.checklist or ()) if is_object(c) and c.get("item"))
        return PendingAnalysis(row.key_sealed or "", checklist, tuple(Turn(*t) for t in turns))

    async def save_analysis(self, tenant_id: UUID, call_id: UUID, analysis: CallAnalysis) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("""
                UPDATE voice_calls SET analysis_status = 'done', analysis_error = NULL, key_sealed = NULL,
                       summary = :summary, sentiment = :sentiment, topics = :topics, reason = :reason,
                       checklist = CAST(:checks AS jsonb), quality_score = :score
                 WHERE tenant_id = :t AND id = :c AND analysis_status = 'pending'"""),
                {"t": tenant_id, "c": call_id, "summary": analysis.summary, "sentiment": analysis.sentiment,
                 "topics": list(analysis.topics), "reason": analysis.reason,
                 "checks": json.dumps([c.to_dict() for c in analysis.checks], ensure_ascii=False)
                 if analysis.checks else None, "score": analysis.score})

    async def fail_analysis(self, tenant_id: UUID, call_id: UUID, code: str) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("""
                UPDATE voice_calls SET analysis_status = 'failed', analysis_error = :code, key_sealed = NULL
                 WHERE tenant_id = :t AND id = :c AND analysis_status = 'pending'"""),
                {"t": tenant_id, "c": call_id, "code": code[:60]})

    async def purge_transcripts(self, tenant_id: UUID, older_than_days: int) -> int:
        async with tenant_session(self._sessions, tenant_id) as s:
            ids = (await s.execute(text("""
                UPDATE voice_calls SET summary = NULL, reason = NULL, checklist = NULL, topics = '{}',
                                       key_sealed = NULL, transcript_purged_at = now()
                 WHERE tenant_id = :t AND transcript_purged_at IS NULL
                   AND created_at < now() - make_interval(days => :days)
                RETURNING id"""), {"t": tenant_id, "days": older_than_days})).scalars().all()
            if ids:
                await s.execute(text("DELETE FROM voice_call_turns WHERE tenant_id = :t AND call_id = ANY(:ids)"),
                                {"t": tenant_id, "ids": list(ids)})
        return len(ids)
