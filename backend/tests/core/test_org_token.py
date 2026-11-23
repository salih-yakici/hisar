"""Kurum belirteci doğrulaması (SG F2): imza, realm, hedef kitle, isteyen istemci, kurum tutarlılığı."""
import json
import time
import uuid

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from hisar_core.errors import AppError
from hisar_core.identity import Actor
from hisar_core.org_token import ORG_TOKEN_HEADER, OrgTokenVerifier
from hisar_core.permissions import Perm

PUB = "https://kc.test"
TID = uuid.uuid4()
_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_OTHER = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _jwks(key=_KEY, kid="k1"):
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    return {"keys": [{**jwk, "kid": kid, "alg": "RS256", "use": "sig"}]}


def _token(key=_KEY, kid="k1", **over):
    now = int(time.time())
    claims = {"iss": f"{PUB}/realms/t-acme", "aud": "hisar-internal", "azp": "hisar-portal", "sub": "u-1",
              "iat": now, "exp": now + 300, "tenant_id": str(TID),
              "permissions": [Perm.CHAT_USE.value, Perm.ASSISTANTS_MANAGE.value, "bilinmeyen.izin"],
              "groups": ["muhasebe", "ik"]}
    claims.update(over)
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm="RS256",
                      headers={"kid": kid})


def _verifier(jwks=None, calls=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request.url.path)
        if "/realms/t-yok/" in request.url.path:
            return httpx.Response(404)
        return httpx.Response(200, json=jwks or _jwks())
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return OrgTokenVerifier(client, public_url=PUB, internal_url="http://kc:8080")


async def test_valid_token_carries_identity_permissions_and_groups():
    calls = []
    v = _verifier(calls=calls)
    tok = await v.verify(_token())
    assert (tok.tenant_id, tok.subject, tok.slug, tok.groups) == (TID, "u-1", "acme", ("ik", "muhasebe"))
    assert Perm.ASSISTANTS_VIEW.value in tok.permissions          # kapsananlar açılır (IMPLIES)
    assert "bilinmeyen.izin" not in tok.permissions
    p = tok.principal()
    assert p.actor is Actor.USER and p.can(Perm.CHAT_USE) and not p.can(Perm.USERS_MANAGE)
    await v.verify(_token())
    assert calls == ["/realms/t-acme/protocol/openid-connect/certs"]   # JWKS realm başına önbellekte
    assert ORG_TOKEN_HEADER == "x-hisar-org-token"


async def test_full_group_paths_are_expanded_with_ancestors():
    """YT3 K4: belirteçte tam yol (`full.path=true`); baştaki / atılır, üst yollar eklenir (etkin gruplar)."""
    tok = await _verifier().verify(_token(groups=["/departman/finans/muhasebe", "/ik"]))
    assert tok.groups == ("departman", "departman/finans", "departman/finans/muhasebe", "ik")
    assert tok.principal().groups == tok.groups


@pytest.mark.parametrize("over", [
    {"aud": "account"}, {"azp": "baska-istemci"}, {"exp": int(time.time()) - 10}, {"tenant_id": None},
    {"tenant_id": "uuid-degil"}, {"iss": f"{PUB}/realms/hisar"}, {"iss": "https://kotu.test/realms/t-acme"},
    {"sub": None},
])
async def test_rejects_wrong_claims(over):
    with pytest.raises(AppError) as e:
        await _verifier().verify(_token(**over))
    assert e.value.status == 401


async def test_rejects_foreign_signature_missing_token_and_deleted_realm():
    v = _verifier()
    for bad in (_token(key=_OTHER), _token(kid="bilinmeyen"), "", None, "cop"):
        with pytest.raises(AppError) as e:
            await v.verify(bad)
        assert e.value.status == 401
    with pytest.raises(AppError) as e:
        await v.verify(_token(iss=f"{PUB}/realms/t-yok"))
    assert e.value.status == 401


async def test_outgoing_token_is_lazy_once_per_context_and_absent_by_default():
    import asyncio
    import contextvars

    from hisar_core.org_token import org_token_headers, provide_org_token

    calls = []

    async def run():
        assert await org_token_headers() == {}                     # arka plan işi: kaynak yok, başlık yok

        async def source():
            calls.append(1)
            return "belirtec"
        provide_org_token(source)
        assert calls == []                                         # iç servise gidilmedikçe alınmaz
        assert await org_token_headers() == {ORG_TOKEN_HEADER: "belirtec"}
        assert await org_token_headers() == {ORG_TOKEN_HEADER: "belirtec"} and calls == [1]
    await asyncio.get_running_loop().create_task(run(), context=contextvars.copy_context())


async def test_deleted_realm_is_not_cached_so_a_new_realm_is_known_at_once():
    """JWKS 404 (silinmiş / henüz açılmamış kurum) → belirteç geçersiz; olumsuz sonuç önbelleğe yazılmaz."""
    from hisar_core.jwks import JwksCache

    statuses = [404, 200]

    def handler(request):
        status = statuses.pop(0)
        return httpx.Response(status, json=_jwks() if status == 200 else {})
    cache = JwksCache(httpx.AsyncClient(transport=httpx.MockTransport(handler)), lambda r: f"http://kc/{r}",
                      realm_may_vanish=True)
    assert await cache.key("t-yeni", "k1") is None
    assert (await cache.key("t-yeni", "k1")).key_id == "k1"
