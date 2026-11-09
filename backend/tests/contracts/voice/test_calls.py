"""voice `PgCallLog` (SES S6, göç 0091): görüşme kaydı yalnızca üst veri; satır kendi kurumunda görünür (RLS), bitiş
nedeni kısıtlı."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.voice.adapters.pg_calls import PgCallLog
from modules.voice.domain.calls import CallSummary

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
