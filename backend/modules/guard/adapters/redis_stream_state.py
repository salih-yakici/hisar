"""`StreamStates`'in Redis uygulaması (KS › Geçit akışı 7): `guard:stream:<kurum>:<anahtar özeti>:<litellm_call_id>`,
`STREAM_TTL_S` ömür (anahtarı çağıran kurar). Değerde metin yok: yargılanmış önek uzunluğu ve özeti (seçenek başına).
Sayılmış (tür, etiket, sonuç) etiketleri ayrı kümede (`…:seen`, `SADD`; KS inceleme): "yeni mi" sorusu atomik."""
from __future__ import annotations

import json
from collections.abc import Sequence

from redis.asyncio import Redis

from hisar_core.json_values import as_object
from modules.guard.ports import StreamState

PREFIX = "guard:stream:"
SEEN_SUFFIX = ":seen"
STREAM_TTL_S = 600


def _member(key: tuple[str, str, str]) -> str:
    return json.dumps(list(key), ensure_ascii=False)


class RedisStreamStates:
    def __init__(self, redis: Redis) -> None:
        self._r = redis

    async def get(self, call_id: str) -> StreamState | None:
        raw = await self._r.get(PREFIX + call_id)
        if not raw:
            return None
        try:
            data = as_object(json.loads(raw))
        except ValueError:
            return None
        judged = {int(k): int(str(v)) for k, v in as_object(data.get("judged")).items() if str(k).isdigit()}
        digests = {int(k): str(v) for k, v in as_object(data.get("digests")).items() if str(k).isdigit()}
        return StreamState(judged, digests)

    async def put(self, call_id: str, state: StreamState) -> None:
        value = {"judged": {str(k): v for k, v in state.judged.items()},
                 "digests": {str(k): v for k, v in state.digests.items()}}
        await self._r.set(PREFIX + call_id, json.dumps(value), ex=STREAM_TTL_S)

    async def first_seen(self, call_id: str, keys: Sequence[tuple[str, str, str]]) -> frozenset[tuple[str, str, str]]:
        unique = list(dict.fromkeys(keys))
        if not unique:
            return frozenset()
        name = PREFIX + call_id + SEEN_SUFFIX
        async with self._r.pipeline(transaction=True) as pipe:
            for key in unique:
                pipe.sadd(name, _member(key))
            pipe.expire(name, STREAM_TTL_S)
            added = await pipe.execute()
        return frozenset(k for k, n in zip(unique, added[:-1], strict=True) if n)
