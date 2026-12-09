"""`StreamStates`'in Redis uygulaması (KS › Geçit akışı 7): `guard:stream:<kurum>:<anahtar özeti>:<litellm_call_id>`,
`STREAM_TTL_S` ömür (anahtarı çağıran kurar). Değerde metin yok: yargılanmış önek uzunluğu ve özeti (seçenek başına),
sayılmış (tür, etiket, sonuç) etiketleri."""
from __future__ import annotations

import json

from redis.asyncio import Redis

from hisar_core.json_values import as_array, as_object
from modules.guard.ports import StreamState

PREFIX = "guard:stream:"
STREAM_TTL_S = 600
_SEEN_PARTS = 3


def _seen(raw: object) -> frozenset[tuple[str, str, str]]:
    out: set[tuple[str, str, str]] = set()
    for item in as_array(raw):
        parts = as_array(item)
        if len(parts) == _SEEN_PARTS:
            out.add((str(parts[0]), str(parts[1]), str(parts[2])))
    return frozenset(out)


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
        return StreamState(judged, _seen(data.get("seen")), digests)

    async def put(self, call_id: str, state: StreamState) -> None:
        value = {"judged": {str(k): v for k, v in state.judged.items()}, "seen": sorted(state.seen),
                 "digests": {str(k): v for k, v in state.digests.items()}}
        await self._r.set(PREFIX + call_id, json.dumps(value), ex=STREAM_TTL_S)
