"""Kurum belirteci, portal tarafı (SG F2): yenileme belirteci oturumda şifreli, değişim akışı, önbellek, düşme."""
import json
import time
import uuid
from dataclasses import replace
from urllib.parse import parse_qs

import httpx
import jwt
import pytest

from hisar_core.crypto import LocalCrypto
from hisar_core.errors import AppError
from hisar_core.secretbox import SecretBox
from modules.platform.adapters.keycloak_oidc import KeycloakOIDC
from modules.platform.adapters.redis_sessions import RedisSessionStore
from modules.platform.domain.login import SessionToken
from modules.platform.domain.session import SessionData
from modules.platform.services.org_tokens import OrgTokens

CRYPTO = LocalCrypto(SecretBox("o" * 32))
TID = uuid.uuid4()


class MemRedis:
    """RedisSessionStore'un kullandığı komutlar (süre tutulmaz; yalnızca yazılan süre kaydedilir)."""

    def __init__(self):
        self.data, self.sets, self.ttl = {}, {}, {}

    async def get(self, k):
        return self.data.get(k)

    async def set(self, k, v, ex=None, keepttl=False, xx=False):
        if xx and k not in self.data:
            return None
        self.data[k] = v
        if ex:
            self.ttl[k] = ex
        return True

    async def getdel(self, k):
        return self.data.pop(k, None)

    async def delete(self, *keys):
        for k in keys:
            self.data.pop(k, None)
            self.sets.pop(k, None)

    async def expire(self, k, s):
        self.ttl[k] = s

    async def smembers(self, k):
        return set(self.sets.get(k, set()))

    def pipeline(self, transaction=True):
        redis = self

        class Pipe:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            def set(self, k, v, ex=None):
                redis.data[k] = v

            def sadd(self, k, v):
                redis.sets.setdefault(k, set()).add(v)

            def expire(self, k, s):
                pass

            async def execute(self):
                return None
        return Pipe()


def _session(**over):
    fields = {"idp_session_id": "sid-1", "realm": "t-acme", "refresh_token": "yenileme-1", **over}
    return SessionData("kc-1", "a@acme.test", True, TID, **fields)


async def test_refresh_token_sealed_in_redis_and_dropped_without_crypto():
    redis = MemRedis()
    store = RedisSessionStore(redis, 600, 3600, crypto=CRYPTO)
    sid = await store.create(_session())
    raw = next(v for k, v in redis.data.items() if k.startswith("sess:") and k.count(":") == 1)
    assert "yenileme-1" not in raw and json.loads(raw)["refresh_sealed"]
    assert (await store.get(sid)).refresh_token == "yenileme-1"
    await store.refreshed(sid, replace(await store.get(sid), refresh_token="yenileme-2"))
    assert (await store.get(sid)).refresh_token == "yenileme-2"
    assert "yenileme-1" not in repr(_session())                  # loga düşmez

    plain = RedisSessionStore(MemRedis(), 600, 3600)
    sid2 = await plain.create(_session())
    assert (await plain.get(sid2)).refresh_token == ""          # şifreleme yoksa saklanmaz


async def test_org_token_cache_sealed_and_cleared_with_session():
    redis = MemRedis()
    store = RedisSessionStore(redis, 600, 3600, crypto=CRYPTO)
    sid = await store.create(_session())
    await store.put_org_token(sid, "kurum-belirteci", 270)
    assert await store.org_token(sid) == "kurum-belirteci"
    assert not any("kurum-belirteci" in str(v) for v in redis.data.values())
    await store.delete(sid)
    assert await store.org_token(sid) is None

    sid = await store.create(_session())
    await store.put_org_token(sid, "kurum-belirteci", 270)
    revoked = await store.revoke(idp_session_id="sid-1")
    assert len(revoked) == 1 and await store.org_token(sid) is None and revoked[0].refresh_token == ""


def _jwt(n: int, exp: float) -> str:
    return jwt.encode({"exp": int(exp), "n": n}, "k" * 32, algorithm="HS256")


def _n(token: str) -> int:
    return jwt.decode(token, options={"verify_signature": False})["n"]


class Idps:
    def __init__(self, perms=("conversations.chat.use",)):
        self.calls, self.perms, self.ended, self.down = [], perms, False, False

    def token_expiry(self, token):
        return jwt.decode(token, options={"verify_signature": False}).get("exp", 0)

    def for_realm(self, realm):
        idps = self

        class Idp:
            async def session_token(self, refresh_token):
                if idps.down:
                    raise AppError("identity_unavailable", 502, "x")
                if idps.ended:
                    raise AppError("not_authenticated", 401, "x")
                idps.calls.append((realm, refresh_token))
                n = len(idps.calls)
                return SessionToken(_jwt(n, time.time() + 300), 300, f"yenileme-{n + 1}", tuple(idps.perms))
        return Idp()


async def test_org_token_is_the_refreshed_access_token_cached_and_refresh_rotates():
    store = RedisSessionStore(MemRedis(), 600, 3600, crypto=CRYPTO)
    idps = Idps()
    tokens = OrgTokens(store, idps)
    sid = await store.create(_session())
    first = await tokens.for_session(sid, await store.get(sid))
    assert _n(first) == 1 and await tokens.for_session(sid, await store.get(sid)) == first   # önbellek
    assert idps.calls == [("t-acme", "yenileme-1")]
    assert (await store.get(sid)).refresh_token == "yenileme-2"                    # Keycloak'ın yenisi
    assert await tokens.for_session("x", _session(realm="")) is None               # kurum realm'i yok


async def test_session_permissions_follow_keycloak_within_five_minutes_and_end_with_it():
    """K7 / §10: portal izin kararını oturumdan verir; Keycloak'taki değişiklik en geç 5 dk'da yansır."""
    now = [1000.0]
    store = RedisSessionStore(MemRedis(), 600, 3600, crypto=CRYPTO)
    idps = Idps(perms=("platform.users.view",))
    tokens = OrgTokens(store, idps, clock=lambda: now[0])
    sid = await store.create(_session(permissions=("conversations.chat.use",), permissions_at=1000.0))
    same = await tokens.current(sid, await store.get(sid))
    assert same.permissions == ("conversations.chat.use",) and idps.calls == []    # taze: Keycloak'a gidilmez
    now[0] += 301
    fresh = await tokens.current(sid, await store.get(sid))
    assert fresh.permissions == ("platform.users.view",) and (await store.get(sid)).permissions_at == now[0]
    now[0] += 301
    idps.ended = True                                                               # Keycloak oturumu kapandı
    with pytest.raises(AppError) as e:
        await tokens.current(sid, await store.get(sid))
    assert e.value.status == 401
    assert (await tokens.current("y", _session(realm="", permissions_at=0))).realm == ""   # realm'siz: dokunulmaz



async def test_keycloak_outage_keeps_last_permissions_for_grace_then_fails():
    """TL 2026-11-19: Keycloak'a ulaşılamazsa izinler `identity_outage_grace_s` kadar daha geçerli; bitmiş oturum değil."""
    now = [1000.0]
    store = RedisSessionStore(MemRedis(), 600, 3600, crypto=CRYPTO)
    idps = Idps()
    tokens = OrgTokens(store, idps, grace_s=900, clock=lambda: now[0])
    sid = await store.create(_session(permissions=("conversations.chat.use",), permissions_at=1000.0))
    idps.down = True
    now[0] += 301
    kept = await tokens.current(sid, await store.get(sid))
    assert kept.permissions == ("conversations.chat.use",) and kept.permissions_at == 1000.0   # tazelenmiş sayılmaz
    now[0] = 1000.0 + 300 + 900
    with pytest.raises(AppError) as e:                                              # ek süre bitti
        await tokens.current(sid, await store.get(sid))
    assert e.value.status == 502
    idps.down, idps.ended = False, True
    now[0] = 1000.0 + 301
    with pytest.raises(AppError) as e:                                              # bitmiş oturum ek süre almaz
        await tokens.current(sid, await store.get(sid))
    assert e.value.status == 401
    idps.ended, idps.down = False, True
    with pytest.raises(AppError):                                                    # 0 = ek süre yok
        await OrgTokens(store, idps, clock=lambda: now[0]).current(sid, await store.get(sid))

def _oidc(handler, assertion=True):
    async def sign(claims):
        return "imzali-istemci-kimligi"
    return KeycloakOIDC(httpx.AsyncClient(transport=httpx.MockTransport(handler)), public_url="http://kc.test",
                        internal_url="http://kc.internal", realm="t-acme", client_id="hisar-portal", client_secret="",
                        redirect_uri="http://api.test/cb", post_logout_uri="http://p.test/",
                        client_assertion=sign if assertion else None)


async def test_keycloak_single_refresh_call_no_exchange():
    forms = []

    def handler(request):
        form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        forms.append(form)
        return httpx.Response(200, json={"access_token": "", "refresh_token": "yeni-yenileme", "expires_in": 300})
    got = await _oidc(handler).session_token("yenileme")
    assert (got.ttl_s, got.refresh_token) == (300, "yeni-yenileme") and "yeni" not in repr(got)
    (refresh,) = forms                                                             # değişim yok: tek çağrı
    assert refresh["grant_type"] == "refresh_token" and refresh["client_assertion"] == "imzali-istemci-kimligi"


@pytest.mark.parametrize("status,code", [(400, 401), (503, 502)])
async def test_keycloak_ended_session_or_outage(status, code):
    with pytest.raises(AppError) as e:
        await _oidc(lambda r: httpx.Response(status, json={"error": "x"})).session_token("y")
    assert e.value.status == code
    with pytest.raises(AppError) as e:          # başvuru realm'i (istemci sırrı) / boş yenileme: kurum belirteci yok
        await _oidc(lambda r: httpx.Response(200), assertion=False).session_token("y")
    assert e.value.status == 401


async def test_voice_renewal_gives_fresh_token_until_session_ends():
    """TL 2026-11-19 "biletle taze belirteç": görüşme yetkisi oturuma bağlı; oturum düşünce 401."""
    store = RedisSessionStore(MemRedis(), 600, 3600, crypto=CRYPTO)
    tokens = OrgTokens(store, Idps())
    sid = await store.create(_session())
    secret = await tokens.renewal(sid, await store.get(sid), 720)
    token, left = await tokens.renew(secret)
    assert _n(token) == 1 and 290 <= left <= 300
    assert await tokens.renewal("x", _session(realm=""), 720) is None
    for bad in ("", "uydurma"):
        with pytest.raises(AppError) as e:
            await tokens.renew(bad)
        assert e.value.status == 401
    await store.delete(sid)
    with pytest.raises(AppError):
        await tokens.renew(secret)
