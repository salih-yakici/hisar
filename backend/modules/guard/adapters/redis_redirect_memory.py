"""`RedirectMemory` ve `JudgeKeyMarks`'ın Redis uygulaması (KYR, ADR-104 Ek 6 madde 3; `redis_stream_state.py`
emsali). Değerde metin yok: yönlendirme belleğinde konu kimlikleri, yargıç anahtarı kaydında yalnızca varlık. Anahtarlar
guard'ın Redis alanında (`guard:*`) ve yalnızca guard ACL'sindeki komutlarla (`infra/compose.yml`: GET, SET, DEL)."""
from __future__ import annotations

import json
from collections.abc import Sequence

from redis.asyncio import Redis

from hisar_core.json_values import as_array
from modules.platform.contract import CALL_KEY_TTL_S

REDIRECT_PREFIX = "guard:redirect:"
JUDGE_KEY_PREFIX = "guard:judgekey:"
REDIRECT_TTL_S = 600             # araç turları bu süre içinde aynı kararı paylaşır (STREAM_TTL_S emsali)


class RedisRedirectMemory:
    def __init__(self, redis: Redis) -> None:
        self._r = redis

    async def recall(self, key: str) -> tuple[str, ...]:
        raw = await self._r.get(REDIRECT_PREFIX + key)
        if not raw:
            return ()
        try:
            return tuple(str(v) for v in as_array(json.loads(raw)))
        except ValueError:
            return ()

    async def remember(self, key: str, topic_ids: Sequence[str]) -> None:
        await self._r.set(REDIRECT_PREFIX + key, json.dumps(list(topic_ids)), ex=REDIRECT_TTL_S)

    async def forget(self, key: str) -> None:
        await self._r.delete(REDIRECT_PREFIX + key)


class RedisJudgeKeyMarks:
    def __init__(self, redis: Redis) -> None:
        self._r = redis

    async def mark(self, key_hash: str) -> None:
        await self._r.set(JUDGE_KEY_PREFIX + key_hash, "1", ex=CALL_KEY_TTL_S)

    async def marked(self, key_hash: str) -> bool:
        return bool(await self._r.get(JUDGE_KEY_PREFIX + key_hash))      # EXISTS guard ACL'sinde yok
