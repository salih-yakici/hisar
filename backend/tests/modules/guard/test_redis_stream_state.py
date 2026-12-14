"""Akış durumu deposu (KS inceleme madde 10): gerçek Redis'te durum gidiş-dönüş, sayılmış bulgu kümesi atomik
(`SADD`) — eşzamanlı turlar aynı bulguyu bir kez "yeni" görür; anahtar ömürlü; eski biçimdeki `seen` alanı yok sayılır."""
import asyncio
import json
from uuid import uuid4

from modules.guard.adapters.redis_stream_state import PREFIX, SEEN_SUFFIX, STREAM_TTL_S, RedisStreamStates
from modules.guard.ports import StreamState

TCKN_MASKED = ("entity", "TCKN", "masked")
WORD_BLOCKED = ("custom", "GIZLI", "blocked")


async def test_state_round_trip_and_old_seen_field_ignored(redis):
    streams, call = RedisStreamStates(redis), f"t:{uuid4()}"
    assert await streams.get(call) is None
    await streams.put(call, StreamState({0: 12}, {0: "abc"}))
    assert await streams.get(call) == StreamState({0: 12}, {0: "abc"})
    await redis.set(PREFIX + call, json.dumps({"judged": {"0": 3}, "seen": [list(TCKN_MASKED)], "digests": {"0": "d"}}))
    assert await streams.get(call) == StreamState({0: 3}, {0: "d"})


async def test_first_seen_is_atomic_across_concurrent_rounds(redis):
    streams, call = RedisStreamStates(redis), f"t:{uuid4()}"
    rounds = await asyncio.gather(*(streams.first_seen(call, [TCKN_MASKED, WORD_BLOCKED, TCKN_MASKED])
                                    for _ in range(8)))
    assert sum(len(r) for r in rounds) == 2                                           # her bulgu tam bir kez yeni
    assert set().union(*rounds) == {TCKN_MASKED, WORD_BLOCKED}
    assert await streams.first_seen(call, [TCKN_MASKED]) == frozenset()
    assert 0 < await redis.ttl(PREFIX + call + SEEN_SUFFIX) <= STREAM_TTL_S
    assert await streams.first_seen(call, []) == frozenset()
