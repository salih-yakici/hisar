"""Kurum belirteci, portal tarafı (SG F2): yenileme belirteci oturumda şifreli, değişim akışı, önbellek, düşme."""
import json
import uuid
from urllib.parse import parse_qs

import httpx
import pytest

from hisar_core.crypto import LocalCrypto
from hisar_core.errors import AppError
from hisar_core.secretbox import SecretBox
from modules.platform.adapters.keycloak_oidc import KeycloakOIDC
from modules.platform.adapters.redis_sessions import RedisSessionStore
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
    await store.set_refresh(sid, "yenileme-2")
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


class Idps:
    def __init__(self):
        self.calls = []

    def for_realm(self, realm):
        idps = self

        class Idp:
            async def org_token(self, refresh_token, audience):
                idps.calls.append((realm, refresh_token, audience))
                return f"belirtec-{len(idps.calls)}", 300, f"yenileme-{len(idps.calls) + 1}"
        return Idp()


async def test_org_tokens_exchange_once_rotate_refresh_and_skip_unmigrated():
    store = RedisSessionStore(MemRedis(), 600, 3600, crypto=CRYPTO)
    idps = Idps()
    tokens = OrgTokens(store, idps)
    sid = await store.create(_session())
    assert await tokens.for_session(sid, await store.get(sid)) == "belirtec-1"
    assert await tokens.for_session(sid, await store.get(sid)) == "belirtec-1"      # önbellekten
    assert idps.calls == [("t-acme", "yenileme-1", "hisar-internal")]
    assert (await store.get(sid)).refresh_token == "yenileme-2"                     # Keycloak'ın yenisi
    assert await tokens.for_session("x", _session(realm="")) is None                # taşınmamış kurum


def _oidc(handler, assertion=True):
    async def sign(claims):
        return "imzali-istemci-kimligi"
    return KeycloakOIDC(httpx.AsyncClient(transport=httpx.MockTransport(handler)), public_url="http://kc.test",
                        internal_url="http://kc.internal", realm="t-acme", client_id="hisar-portal", client_secret="",
                        redirect_uri="http://api.test/cb", post_logout_uri="http://p.test/",
                        client_assertion=sign if assertion else None)


async def test_keycloak_refresh_then_standard_exchange():
    forms = []

    def handler(request):
        form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
        forms.append(form)
        if form["grant_type"] == "refresh_token":
            return httpx.Response(200, json={"access_token": "erisim", "refresh_token": "yeni-yenileme"})
        return httpx.Response(200, json={"access_token": "kurum", "expires_in": 300})
    assert await _oidc(handler).org_token("yenileme", "hisar-internal") == ("kurum", 300, "yeni-yenileme")
    refresh, exchange = forms
    assert refresh["refresh_token"] == "yenileme" and refresh["client_assertion"] == "imzali-istemci-kimligi"
    assert exchange["grant_type"] == "urn:ietf:params:oauth:grant-type:token-exchange"
    assert (exchange["subject_token"], exchange["audience"]) == ("erisim", "hisar-internal")
    assert exchange["client_assertion"] == "imzali-istemci-kimligi" and "client_secret" not in exchange


@pytest.mark.parametrize("status,code", [(400, 401), (503, 502)])
async def test_keycloak_ended_session_or_outage(status, code):
    with pytest.raises(AppError) as e:
        await _oidc(lambda r: httpx.Response(status, json={"error": "x"})).org_token("y", "hisar-internal")
    assert e.value.status == code
    with pytest.raises(AppError) as e:          # başvuru realm'i (istemci sırrı) / boş yenileme: kurum belirteci yok
        await _oidc(lambda r: httpx.Response(200), assertion=False).org_token("y", "hisar-internal")
    assert e.value.status == 401


async def test_voice_renewal_gives_fresh_token_until_session_ends():
    """TL 2026-11-19 "biletle taze belirteç": görüşme yetkisi oturuma bağlı; oturum düşünce 401."""
    store = RedisSessionStore(MemRedis(), 600, 3600, crypto=CRYPTO)
    tokens = OrgTokens(store, Idps())
    sid = await store.create(_session())
    secret = await tokens.renewal(sid, await store.get(sid), 720)
    assert secret and await tokens.renew(secret) == "belirtec-1"
    assert await tokens.renewal("x", _session(realm=""), 720) is None
    for bad in ("", "uydurma"):
        with pytest.raises(AppError) as e:
            await tokens.renew(bad)
        assert e.value.status == 401
    await store.delete(sid)
    with pytest.raises(AppError):
        await tokens.renew(secret)
