"""SessionStore, LoginStateStore, RateLimiter — Redis uygulamaları."""
import hashlib
import json
import secrets

from redis.asyncio import Redis

from portal_api.domain.login import LoginState
from portal_api.domain.session import SessionData


def _digest(value: str) -> str:
    # Redis'te ham kimlik tutulmaz: döküm ele geçse bile kullanılabilir oturum vermez
    return hashlib.sha256(value.encode()).hexdigest()


class RedisSessionStore:
    def __init__(self, redis: Redis, ttl_s: int) -> None:
        self._redis, self._ttl = redis, ttl_s

    async def create(self, data: SessionData) -> str:
        session_id = secrets.token_urlsafe(32)
        await self._redis.set(f"sess:{_digest(session_id)}", json.dumps(data.to_dict()), ex=self._ttl)
        return session_id

    async def get(self, session_id: str) -> SessionData | None:
        key = f"sess:{_digest(session_id)}"
        raw = await self._redis.get(key)
        if raw is None:
            return None
        await self._redis.expire(key, self._ttl)   # kayan süre
        return SessionData.from_dict(json.loads(raw))

    async def delete(self, session_id: str) -> None:
        await self._redis.delete(f"sess:{_digest(session_id)}")


class RedisLoginStateStore:
    def __init__(self, redis: Redis, ttl_s: int) -> None:
        self._redis, self._ttl = redis, ttl_s

    async def put(self, login: LoginState) -> None:
        payload = {"nonce": login.nonce, "code_verifier": login.code_verifier, "next_path": login.next_path}
        await self._redis.set(f"login:{_digest(login.state)}", json.dumps(payload), ex=self._ttl)

    async def pop(self, state: str) -> LoginState | None:
        raw = await self._redis.getdel(f"login:{_digest(state)}")
        if raw is None:
            return None
        d = json.loads(raw)
        return LoginState(state=state, nonce=d["nonce"], code_verifier=d["code_verifier"], next_path=d["next_path"])


class RedisRateLimiter:
    """Sabit pencere: ilk istekte süre başlar. Kesinlik değil kötüye kullanımı kesmek için."""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def hit(self, bucket: str, limit: int, window_s: int) -> bool:
        key = f"rl:{bucket}"
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key, window_s, nx=True)
            count, _ = await pipe.execute()
        return count <= limit
