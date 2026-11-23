"""Seslendirme kayıtlarının Postgres uygulaması (göç 0087; SES S4b): RLS + açık tenant_id (ANAYASA §7.1). Yalnızca
üst veri — metin ve ses yok."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import affected, tenant_session
from modules.voice.contract import Synthesis, SynthesisChannel
from modules.voice.ports import SynthesisEntry

_COLS = "id, voice, voice_name, channel, actor, chars, duration_ms, created_at"


def _row(r: Row[Any]) -> Synthesis:
    return Synthesis(r.id, r.voice, r.voice_name, SynthesisChannel(r.channel), r.actor, r.chars, r.duration_ms,
                     r.created_at)


class PgSynthesisLog:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def record(self, tenant_id: UUID, entry: SynthesisEntry) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await s.execute(text("""
                INSERT INTO voice_syntheses (tenant_id, voice, voice_id, voice_name, channel, actor, chars, duration_ms)
                VALUES (:t, :voice, :voice_id, :name, :channel, :actor, :chars, :ms)"""),
                {"t": tenant_id, "voice": entry.voice, "voice_id": entry.voice_id, "name": entry.voice_name,
                 "channel": entry.channel, "actor": entry.actor, "chars": entry.chars, "ms": entry.duration_ms})

    async def for_voice(self, tenant_id: UUID, voice_id: UUID, limit: int) -> list[Synthesis]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(text(f"""
                SELECT {_COLS} FROM voice_syntheses WHERE tenant_id = :t AND voice_id = :v
                 ORDER BY created_at DESC LIMIT :n"""), {"t": tenant_id, "v": voice_id, "n": limit})).all()
        return [_row(r) for r in rows]

    async def near_duration(self, tenant_id: UUID, duration_ms: int, tolerance_ms: int,
                            limit: int) -> list[Synthesis]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(text(f"""
                SELECT {_COLS} FROM voice_syntheses
                 WHERE tenant_id = :t AND duration_ms BETWEEN :lo AND :hi
                 ORDER BY created_at DESC LIMIT :n"""),
                {"t": tenant_id, "lo": duration_ms - tolerance_ms, "hi": duration_ms + tolerance_ms,
                 "n": limit})).all()
        return [_row(r) for r in rows]

    async def purge(self, tenant_id: UUID, older_than_days: int) -> int:
        async with tenant_session(self._sessions, tenant_id) as s:
            result = await affected(s, text("""
                DELETE FROM voice_syntheses
                 WHERE tenant_id = :t AND created_at < now() - make_interval(days => :d)"""),
                {"t": tenant_id, "d": older_than_days})
        return result
