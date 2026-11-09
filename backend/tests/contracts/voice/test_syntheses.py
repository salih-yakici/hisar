"""voice `SynthesisLog` (ANAYASA §9 sözleşme testi; SES S4b). Aynı testler sahte depoya ve Postgres'e.

Kütüphanede sesin kullanım geçmişi ve "Bu ses bizde mi üretildi?" eşleşmesi buna dayanır: kayıt yalnızca o kurumda
görünür, ses kimliğine ve süreye göre süzülür (yeniden eskiye), saklama süresini aşan satır silinir.
"""
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.voice.adapters.pg_syntheses import PgSynthesisLog
from modules.voice.ports import SynthesisEntry
from tests.contracts.voice.fakes import FakeSynthesisLog

SEED_MS = 777                                    # tohum satırının süresi (tests/fixtures/db.py)


@pytest.fixture(params=["sahte", "postgres"])
async def log(request, app_engine, tenants):
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    if request.param == "sahte":
        yield FakeSynthesisLog(), a, b, None
        return
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    yield PgSynthesisLog(sessions), a, b, sessions
    for tenant in (a, b):                        # tohum satırı kalır
        async with tenant_session(sessions, tenant) as s:
            await s.execute(text("DELETE FROM voice_syntheses WHERE tenant_id = :t AND actor <> 'tohum'"),
                            {"t": tenant})


def entry(voice_id=None, ms=3000, channel="api"):
    return SynthesisEntry(str(voice_id) if voice_id else "varsayilan", voice_id,
                          "Duyuru" if voice_id else "Varsayılan", channel, "ivr", 42, ms)


async def test_usage_is_per_voice_newest_first_and_per_tenant(log):
    store, a, b, _ = log
    voice = uuid4()
    await store.record(a, entry(voice, 3000))
    await store.record(a, entry(voice, 5000, "studio"))
    await store.record(a, entry(None, 3000))
    await store.record(b, entry(voice, 3000))
    rows = await store.for_voice(a, voice, 10)
    assert [(r.duration_ms, r.channel, r.voice_name) for r in rows] == [(5000, "studio", "Duyuru"),
                                                                        (3000, "api", "Duyuru")]
    assert rows[0].voice == str(voice) and rows[0].actor == "ivr" and rows[0].chars == 42
    assert len(await store.for_voice(a, voice, 1)) == 1
    assert len(await store.for_voice(b, voice, 10)) == 1


async def test_near_duration_matches_within_tolerance_only_in_tenant(log):
    store, a, b, _ = log
    await store.record(a, entry(None, 10_000))
    await store.record(a, entry(None, 10_900))
    await store.record(a, entry(None, 12_500))
    await store.record(b, entry(None, 10_000))
    found = [r.duration_ms for r in await store.near_duration(a, 10_000, 1_000, 10) if r.duration_ms != SEED_MS]
    assert found == [10_900, 10_000]


async def test_purge_keeps_recent_rows(log):
    store, a, _, sessions = log
    await store.record(a, entry(None, 4000))
    if sessions is not None:                     # Postgres: eski satır elle yaşlandırılır
        async with tenant_session(sessions, a) as s:
            await s.execute(text("UPDATE voice_syntheses SET created_at = now() - interval '400 days' "
                                 "WHERE tenant_id = :t AND duration_ms = 4000"), {"t": a})
        assert await store.purge(a, 365) == 1
    assert [r.duration_ms for r in await store.near_duration(a, SEED_MS, 0, 10)] == ([SEED_MS] if sessions else [])
    await store.record(a, entry(None, 6000))
    assert await store.purge(a, 365) == 0
