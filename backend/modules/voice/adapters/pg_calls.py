"""Sesli görüşme kaydının Postgres uygulaması (göç 0091; SES S6): yalnızca üst veri, RLS + açık tenant_id."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.voice.domain.calls import CallSummary


class PgCallLog:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def record(self, tenant_id: UUID, actor: str, call: CallSummary) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("""
                INSERT INTO voice_calls (tenant_id, assistant, actor, duration_s, turns, stt_avg_ms, stt_max_ms,
                                         llm_avg_ms, llm_max_ms, tts_avg_ms, tts_max_ms, end_reason, errors)
                VALUES (:t, :a, :actor, :d, :turns, :sa, :sm, :la, :lm, :ta, :tm, :reason, :errors)"""),
                {"t": tenant_id, "a": call.assistant, "actor": actor, "d": call.duration_s, "turns": call.turns,
                 "sa": call.stt[0], "sm": call.stt[1], "la": call.llm[0], "lm": call.llm[1], "ta": call.tts[0],
                 "tm": call.tts[1], "reason": call.end_reason, "errors": list(call.errors)})
