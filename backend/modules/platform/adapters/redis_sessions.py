"""SessionStore, LoginStateStore — Redis uygulamaları (hız sınırı `hisar_core.ratelimit`). Çağrı anahtarı deposu
platformun (`modules/platform/adapters/redis_call_keys.py`, H20 adım 9)."""
import hashlib
import json
import secrets
import time

from redis.asyncio import Redis

from modules.platform.domain.login import LoginState
from modules.platform.domain.session import SessionData


def _digest(value: str) -> str:
    # Redis'te ham kimlik tutulmaz: döküm ele geçse bile kullanılabilir oturum vermez
    return hashlib.sha256(value.encode()).hexdigest()


class RedisSessionStore:
    """Oturum: sess:<özet>. Boşta kalma = TTL (her istekte yenilenir), mutlak üst sınır =
    created_at (yenilenmez). Arka kanal çıkışı için dizinler: sess:sid:<sid>, sess:sub:<sub>."""

    def __init__(self, redis: Redis, idle_s: int, max_age_s: int, prefix: str = "") -> None:
        """`prefix`: operatör konsolu `ops:` ile ayrı ACL kullanıcısının anahtar alanında tutar (ADR-029)."""
        self._redis, self._idle, self._max, self._p = redis, idle_s, max_age_s, prefix

    async def create(self, data: SessionData) -> str:
        session_id = secrets.token_urlsafe(32)
        digest = _digest(session_id)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.set(f"{self._p}sess:{digest}", json.dumps(data.to_dict()), ex=self._idle)
            for index in self._indexes(data):
                pipe.sadd(index, digest)
                pipe.expire(index, self._max)
            await pipe.execute()
        return session_id

    async def get(self, session_id: str) -> SessionData | None:
        key = f"{self._p}sess:{_digest(session_id)}"
        raw = await self._redis.get(key)
        if raw is None:
            return None
        data = SessionData.from_dict(json.loads(raw))
        if data.expired(time.time(), self._max):
            await self._redis.delete(key)
            return None
        await self._redis.expire(key, self._idle)   # boşta kalma süresi kayar, mutlak süre kaymaz
        return data

    async def delete(self, session_id: str) -> None:
        await self._redis.delete(f"{self._p}sess:{_digest(session_id)}")

    async def revoke(self, *, idp_session_id: str | None = None, subject: str | None = None) -> list[SessionData]:
        indexes = [i for i in (f"{self._p}sess:sid:{idp_session_id}" if idp_session_id else None,
                               f"{self._p}sess:sub:{subject}" if subject else None) if i]
        digests: set[str] = set()
        for index in indexes:
            digests |= await self._redis.smembers(index)
        revoked = []
        for d in digests:       # GETDEL: silinen oturumun kurumu denetim kaydına (Y11); süresi dolmuşsa None
            if raw := await self._redis.getdel(f"{self._p}sess:{d}"):
                revoked.append(SessionData.from_dict(json.loads(raw)))
        if indexes:
            await self._redis.delete(*indexes)
        return revoked

    def _indexes(self, data: SessionData) -> list[str]:
        out = [f"{self._p}sess:sub:{data.subject}"]
        if data.idp_session_id:
            out.append(f"{self._p}sess:sid:{data.idp_session_id}")
        return out


class RedisLoginStateStore:
    def __init__(self, redis: Redis, ttl_s: int, prefix: str = "") -> None:
        self._redis, self._ttl, self._p = redis, ttl_s, prefix

    async def put(self, login: LoginState) -> None:
        payload = {"nonce": login.nonce, "code_verifier": login.code_verifier, "next_path": login.next_path,
                   "realm": login.realm}
        await self._redis.set(f"{self._p}login:{_digest(login.state)}", json.dumps(payload), ex=self._ttl)

    async def pop(self, state: str) -> LoginState | None:
        raw = await self._redis.getdel(f"{self._p}login:{_digest(state)}")
        if raw is None:
            return None
        d = json.loads(raw)
        return LoginState(state=state, nonce=d["nonce"], code_verifier=d["code_verifier"], next_path=d["next_path"],
                          realm=d.get("realm") or "")


