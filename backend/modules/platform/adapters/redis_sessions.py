"""SessionStore, LoginStateStore — Redis uygulamaları (hız sınırı `hisar_core.ratelimit`). Çağrı anahtarı deposu
platformun (`modules/platform/adapters/redis_call_keys.py`, H20 adım 9)."""
import hashlib
import json
import secrets
import time
from collections.abc import Awaitable
from typing import Protocol, cast

from redis.asyncio import Redis

from hisar_core.crypto import Crypto, CryptoError
from modules.platform.domain.login import LoginState
from modules.platform.domain.session import SessionData


def _digest(value: str) -> str:
    # Redis'te ham kimlik tutulmaz: döküm ele geçse bile kullanılabilir oturum vermez
    return hashlib.sha256(value.encode()).hexdigest()


class _SetMembers(Protocol):
    def smembers(self, name: str) -> Awaitable[set[str]]: ...


class RedisSessionStore:
    """Oturum: sess:<özet>. Boşta kalma = TTL (her istekte yenilenir), mutlak üst sınır =
    created_at (yenilenmez). Arka kanal çıkışı için dizinler: sess:sid:<sid>, sess:sub:<sub>.

    Kurum belirteci (SG F2): yenileme belirteci oturum kaydında kasayla şifreli (`refresh_sealed`, bağlam kişinin
    kimliği); kurum belirteci süresince sess:otk:<özet>'te şifreli önbellek. Oturum silinince ikisi de gider.
    Şifreleme yoksa yenileme belirteci hiç saklanmaz (kurum belirteci alınamaz)."""

    def __init__(self, redis: Redis, idle_s: int, max_age_s: int, prefix: str = "",
                 crypto: Crypto | None = None) -> None:
        """`prefix`: operatör konsolu `ops:` ile ayrı ACL kullanıcısının anahtar alanında tutar (ADR-029)."""
        self._redis, self._idle, self._max, self._p = redis, idle_s, max_age_s, prefix
        self._crypto = crypto

    async def _dump(self, data: SessionData) -> str:
        d = data.to_dict()
        refresh = d.pop("refresh_token", "")
        if refresh and self._crypto is not None:
            d["refresh_sealed"] = await self._crypto.seal(refresh, f"sess-refresh:{data.subject}")
        return json.dumps(d)

    async def _load(self, raw: str | bytes) -> SessionData:
        d = json.loads(raw)
        sealed = d.pop("refresh_sealed", None)
        d.pop("refresh_token", None)
        if sealed and self._crypto is not None:
            try:
                d["refresh_token"] = await self._crypto.open(sealed, f"sess-refresh:{d['subject']}")
            except CryptoError:           # çözülemeyen: kurum belirteci alınamaz → yeniden giriş
                d["refresh_token"] = ""
        return SessionData.from_dict(d)

    async def create(self, data: SessionData) -> str:
        session_id = secrets.token_urlsafe(32)
        digest = _digest(session_id)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.set(f"{self._p}sess:{digest}", await self._dump(data), ex=self._idle)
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
        data = await self._load(raw)
        if data.expired(time.time(), self._max):
            await self._redis.delete(key, f"{self._p}sess:otk:{_digest(session_id)}")
            return None
        await self._redis.expire(key, self._idle)   # boşta kalma süresi kayar, mutlak süre kaymaz
        return data

    async def delete(self, session_id: str) -> None:
        digest = _digest(session_id)
        await self._redis.delete(f"{self._p}sess:{digest}", f"{self._p}sess:otk:{digest}")

    async def refreshed(self, session_id: str, data: SessionData) -> None:
        """Tazelenen oturum (yeni yenileme belirteci, izinler ve zamanı); kalan TTL korunur. Oturum silinmişse (çıkış,
        arka kanal çıkışı) yeniden yazılmaz."""
        key = f"{self._p}sess:{_digest(session_id)}"
        await self._redis.set(key, await self._dump(data), keepttl=True, xx=True)

    async def org_token(self, session_id: str) -> str | None:
        key = f"{self._p}sess:otk:{_digest(session_id)}"
        raw = await self._redis.get(key)
        if raw is None or self._crypto is None:
            return None
        try:
            return await self._crypto.open(raw.decode() if isinstance(raw, bytes) else raw, key)
        except CryptoError:
            return None

    async def put_org_token(self, session_id: str, token: str, ttl_s: int) -> None:
        if self._crypto is None or ttl_s <= 0:
            return
        key = f"{self._p}sess:otk:{_digest(session_id)}"
        await self._redis.set(key, await self._crypto.seal(token, key), ex=ttl_s)

    async def put_renewal(self, secret: str, session_id: str, ttl_s: int) -> bool:
        """Uzun görüşmenin belirteç yenileme yetkisi (SG F2, ses): gizli değer → oturum (şifreli); oturum düşünce
        yetki de işe yaramaz (oturum okunamaz). Şifreleme yoksa saklanmaz (False)."""
        if self._crypto is None:
            return False
        key = f"{self._p}sess:renew:{_digest(secret)}"
        await self._redis.set(key, await self._crypto.seal(session_id, key), ex=ttl_s)
        return True

    async def renewal_session(self, secret: str) -> str | None:
        key = f"{self._p}sess:renew:{_digest(secret)}"
        raw = await self._redis.get(key)
        if raw is None or self._crypto is None:
            return None
        try:
            return await self._crypto.open(raw.decode() if isinstance(raw, bytes) else raw, key)
        except CryptoError:
            return None

    async def revoke(self, *, idp_session_id: str | None = None, subject: str | None = None) -> list[SessionData]:
        indexes = [i for i in (f"{self._p}sess:sid:{idp_session_id}" if idp_session_id else None,
                               f"{self._p}sess:sub:{subject}" if subject else None) if i]
        digests: set[str] = set()
        for index in indexes:
            # redis-py `smembers`'i eşzamanlı ve eşzamansız istemci için tek imzayla, öğe türü bilinmeyen
            # (`Awaitable[Set] | Set`) tipler: eşzamansız istemcinin gerçek imzası `_SetMembers`
            digests |= await cast(_SetMembers, self._redis).smembers(index)
        revoked: list[SessionData] = []
        for d in digests:       # GETDEL: silinen oturumun kurumu denetim kaydına (Y11); süresi dolmuşsa None
            await self._redis.delete(f"{self._p}sess:otk:{d}")
            if raw := await self._redis.getdel(f"{self._p}sess:{d}"):
                revoked.append(SessionData.from_dict({k: v for k, v in json.loads(raw).items()
                                                      if k != "refresh_sealed"}))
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
        await self._redis.set(f"{self._p}login:{_digest(login.oidc_state)}", json.dumps(payload), ex=self._ttl)

    async def pop(self, state: str) -> LoginState | None:
        raw = await self._redis.getdel(f"{self._p}login:{_digest(state)}")
        if raw is None:
            return None
        d = json.loads(raw)
        return LoginState(oidc_state=state, nonce=d["nonce"], code_verifier=d["code_verifier"],
                          next_path=d["next_path"], realm=d.get("realm") or "")


