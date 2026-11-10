"""voice `PgCallLog` (SES S6, S6b; göç 0091, 0092): üst veri, konuşma ölçüleri ve turlar aynı transaction'da; satır ve
turlar kendi kurumunda görünür (RLS), bitiş nedeni kısıtlı. Saklama: süresi dolan görüşmenin turları ve analiz metni
silinir, üst veri ve puan kalır; yeni görüşmeye dokunulmaz."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.voice.adapters.pg_calls import PgCallLog
from modules.voice.domain.calls import CallSummary, Turn

CALL = CallSummary("destek", 42.4, 3, (210, 400), (900, None), (None, None), "silence", ("budget_exceeded",))


async def test_call_is_recorded_per_tenant(app_engine, tenants):
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgCallLog(sessions)
    try:
        await log.record(a, "u-1", CALL)
        async with tenant_session(sessions, a) as s:
            row = (await s.execute(text("SELECT assistant, actor, duration_s, turns, stt_avg_ms, llm_max_ms, "
                                        "tts_avg_ms, end_reason, errors FROM voice_calls WHERE actor = 'u-1'"))).one()
        assert tuple(row) == ("destek", "u-1", 42.4, 3, 210, None, None, "silence", ["budget_exceeded"])
        async with tenant_session(sessions, b) as s:
            assert (await s.execute(text("SELECT count(*) FROM voice_calls WHERE actor = 'u-1'"))).scalar_one() == 0
        with pytest.raises(DBAPIError):
            await log.record(a, "u-1", CallSummary("destek", 1, 0, (None, None), (None, None), (None, None),
                                                   "bilinmez", ()))
    finally:
        async with tenant_session(sessions, a) as s:
            await s.execute(text("DELETE FROM voice_calls WHERE actor = 'u-1'"))


async def test_turns_are_stored_with_the_call_and_purged_after_retention(app_engine, tenants):
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    log = PgCallLog(sessions)
    call = CallSummary("destek", 20.0, 1, (None, None), (None, None), (None, None), "silence", ("stt:x",),
                       8.5, 6.0, 1, (1100, 1800),
                       (Turn("assistant", "Merhaba", 300), Turn("user", "İzin kaç gün?", 2000),
                        Turn("assistant", "On dört", 4000, True)))
    try:
        old, new = await log.record(a, "u-2", call), await log.record(a, "u-2", call)
        async with tenant_session(sessions, a) as s:
            rows = (await s.execute(text("SELECT seq, role, text, at_ms, interrupted FROM voice_call_turns "
                                         "WHERE call_id = :c ORDER BY seq"), {"c": new})).all()
            metrics = (await s.execute(text("SELECT user_talk_s, bot_talk_s, interruptions, latency_avg_ms, "
                                            "latency_p95_ms, analysis_status FROM voice_calls WHERE id = :c"),
                                       {"c": new})).one()
            await s.execute(text("UPDATE voice_calls SET created_at = now() - interval '31 days', summary = 'özet', "
                                 "sentiment = 'olumlu', quality_score = 0.5, topics = '{izin}' WHERE id = :c"),
                            {"c": old})
        assert [tuple(r) for r in rows] == [(0, "assistant", "Merhaba", 300, False), (1, "user", "İzin kaç gün?",
                                            2000, False), (2, "assistant", "On dört", 4000, True)]
        assert tuple(metrics) == (8.5, 6.0, 1, 1100, 1800, "none")
        async with tenant_session(sessions, b) as s:
            assert (await s.execute(text("SELECT count(*) FROM voice_call_turns WHERE call_id = :c"),
                                    {"c": new})).scalar_one() == 0
            with pytest.raises(DBAPIError):
                await s.execute(text("INSERT INTO voice_call_turns (tenant_id, call_id, seq, role, text, at_ms) "
                                     "VALUES (:t, :c, 9, 'user', 'x', 1)"), {"t": a, "c": new})
        assert await log.purge_transcripts(b, 30) == 0
        assert await log.purge_transcripts(a, 30) == 1
        assert await log.purge_transcripts(a, 30) == 0
        async with tenant_session(sessions, a) as s:
            left = dict((await s.execute(text("SELECT call_id, count(*) FROM voice_call_turns WHERE call_id IN "
                                              "(:o, :n) GROUP BY call_id"), {"o": old, "n": new})).all())
            purged = (await s.execute(text("SELECT summary, topics, sentiment, quality_score, duration_s, "
                                           "transcript_purged_at IS NOT NULL FROM voice_calls WHERE id = :c"),
                                      {"c": old})).one()
        assert left == {new: 3}
        assert tuple(purged) == (None, [], "olumlu", 0.5, 20.0, True)
    finally:
        async with tenant_session(sessions, a) as s:
            await s.execute(text("DELETE FROM voice_calls WHERE actor = 'u-2'"))
