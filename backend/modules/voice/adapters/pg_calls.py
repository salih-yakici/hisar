"""Sesli görüşme kaydının Postgres uygulaması (göç 0091, 0092; SES S6, S6b): üst veri, konuşma ölçüleri ve turlar
(denetim izi) aynı transaction'da; RLS + açık tenant_id. Saklama süresi dolunca turlar ve analiz metni silinir."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.voice.domain.calls import CallSummary


class PgCallLog:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def record(self, tenant_id: UUID, actor: str, call: CallSummary) -> UUID:
        async with tenant_session(self._sessions, tenant_id) as s:
            call_id = (await s.execute(text("""
                INSERT INTO voice_calls (tenant_id, assistant, actor, duration_s, turns, stt_avg_ms, stt_max_ms,
                                         llm_avg_ms, llm_max_ms, tts_avg_ms, tts_max_ms, end_reason, errors,
                                         user_talk_s, bot_talk_s, interruptions, latency_avg_ms, latency_p95_ms)
                VALUES (:t, :a, :actor, :d, :turns, :sa, :sm, :la, :lm, :ta, :tm, :reason, :errors,
                        :ut, :bt, :intr, :lat, :p95)
                RETURNING id"""),
                {"t": tenant_id, "a": call.assistant, "actor": actor, "d": call.duration_s, "turns": call.turns,
                 "sa": call.stt[0], "sm": call.stt[1], "la": call.llm[0], "lm": call.llm[1], "ta": call.tts[0],
                 "tm": call.tts[1], "reason": call.end_reason, "errors": list(call.errors),
                 "ut": call.user_talk_s, "bt": call.bot_talk_s, "intr": call.interruptions,
                 "lat": call.latency[0], "p95": call.latency[1]})).scalar_one()
            if call.transcript:
                await s.execute(text("""
                    INSERT INTO voice_call_turns (tenant_id, call_id, seq, role, text, at_ms, interrupted)
                    VALUES (:t, :c, :seq, :role, :text, :at, :intr)"""),
                    [{"t": tenant_id, "c": call_id, "seq": i, "role": turn.role, "text": turn.text, "at": turn.at_ms,
                      "intr": turn.interrupted} for i, turn in enumerate(call.transcript)])
        return call_id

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
