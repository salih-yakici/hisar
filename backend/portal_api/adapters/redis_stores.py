"""SessionStore, LoginStateStore, RateLimiter — Redis uygulamaları. Çağrı anahtarı deposu platformun
(`modules/platform/adapters/redis_call_keys.py`, H20 adım 9)."""
import hashlib
import json
import secrets
import time
from datetime import datetime
from uuid import UUID

from redis.asyncio import Redis

from portal_api.domain.embed import EmbedSession
from portal_api.domain.login import LoginState
from portal_api.domain.session import SessionData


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

    async def revoke(self, *, idp_session_id: str | None = None, subject: str | None = None) -> int:
        indexes = [i for i in (f"{self._p}sess:sid:{idp_session_id}" if idp_session_id else None,
                               f"{self._p}sess:sub:{subject}" if subject else None) if i]
        digests: set[str] = set()
        for index in indexes:
            digests |= await self._redis.smembers(index)
        if digests:
            await self._redis.delete(*(f"{self._p}sess:{d}" for d in digests))
        if indexes:
            await self._redis.delete(*indexes)
        return len(digests)

    def _indexes(self, data: SessionData) -> list[str]:
        out = [f"{self._p}sess:sub:{data.subject}"]
        if data.idp_session_id:
            out.append(f"{self._p}sess:sid:{data.idp_session_id}")
        return out


class RedisLoginStateStore:
    def __init__(self, redis: Redis, ttl_s: int, prefix: str = "") -> None:
        self._redis, self._ttl, self._p = redis, ttl_s, prefix

    async def put(self, login: LoginState) -> None:
        payload = {"nonce": login.nonce, "code_verifier": login.code_verifier, "next_path": login.next_path}
        await self._redis.set(f"{self._p}login:{_digest(login.state)}", json.dumps(payload), ex=self._ttl)

    async def pop(self, state: str) -> LoginState | None:
        raw = await self._redis.getdel(f"{self._p}login:{_digest(state)}")
        if raw is None:
            return None
        d = json.loads(raw)
        return LoginState(state=state, nonce=d["nonce"], code_verifier=d["code_verifier"], next_path=d["next_path"])


class RedisRateLimiter:
    """Sabit pencere: ilk istekte süre başlar. Kesinlik değil kötüye kullanımı kesmek için."""

    def __init__(self, redis: Redis, prefix: str = "") -> None:
        self._redis, self._p = redis, prefix

    async def hit(self, bucket: str, limit: int, window_s: int) -> bool:
        key = f"{self._p}rl:{bucket}"
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key, window_s, nx=True)
            count, _ = await pipe.execute()
        return count <= limit


class RedisEmbedSessionStore:
    """Gömme oturumları (ADR-020): `embedsess:<belirteç özeti>`; ham belirteç saklanmaz."""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def put(self, digest: str, session: EmbedSession, ttl_s: int) -> None:
        await self._redis.set(f"embedsess:{digest}", json.dumps({
            "tenant_id": str(session.tenant_id), "assistant_id": str(session.assistant_id),
            "assistant_slug": session.assistant_slug, "assistant_name": session.assistant_name,
            "groups": list(session.groups), "restricted": session.restricted, "origins": list(session.origins),
            "expires_at": session.expires_at.isoformat(), "preview": session.preview,
            "user_id": session.user_id, "user_name": session.user_name, "environment": session.environment},
            ensure_ascii=False), ex=ttl_s)

    async def get(self, digest: str) -> EmbedSession | None:
        raw = await self._redis.get(f"embedsess:{digest}")
        if not raw:
            return None
        d = json.loads(raw)
        return EmbedSession(UUID(d["tenant_id"]), UUID(d["assistant_id"]), d["assistant_slug"], d["assistant_name"],
                            tuple(d["groups"]), bool(d["restricted"]), tuple(d["origins"]),
                            datetime.fromisoformat(d["expires_at"]), bool(d.get("preview", False)),
                            d.get("user_id"), d.get("user_name"), d.get("environment") or "production")
