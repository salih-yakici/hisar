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


def _verifier(tenant_of=None, jwks=None, calls=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request.url.path)
        if "/realms/t-yok/" in request.url.path:
            return httpx.Response(404)
        return httpx.Response(200, json=jwks or _jwks())
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return OrgTokenVerifier(client, public_url=PUB, internal_url="http://kc:8080", tenant_of=tenant_of)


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


async def test_directory_must_agree_with_realm_claim():
    async def directory(slug):
        return TID if slug == "acme" else None
    assert (await _verifier(tenant_of=directory).verify(_token())).tenant_id == TID

    async def other(slug):
        return uuid.uuid4()
    with pytest.raises(AppError):
        await _verifier(tenant_of=other).verify(_token())


async def test_fastapi_dependency_reads_header():
    from fastapi import Depends, FastAPI

    from hisar_core.errors import install
    from hisar_core.org_token import OrgToken, org_token_dependency

    verifier = _verifier()
    app = FastAPI()
    install(app, "test")

    @app.get("/x")
    async def x(tok: OrgToken = Depends(org_token_dependency(lambda r: verifier))):
        return {"tenant": str(tok.tenant_id)}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        assert (await c.get("/x", headers={ORG_TOKEN_HEADER: _token()})).json() == {"tenant": str(TID)}
        assert (await c.get("/x")).status_code == 401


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
