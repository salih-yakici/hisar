"""İş belirteci (SG F2 K3; TL 2026-11-19): kasada imzalı (RS256), kurum başına önbellekte; doğrulayan yalnızca açık
anahtarla, imzalayanın adı kid ile aynı olmalı."""
import json
import time
import uuid

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from hisar_core.job_token import JobTokens, JobTokenVerifier

AUD = "sandbox-service"
TENANT, OTHER = uuid.uuid4(), uuid.uuid4()
_KEYS = {name: rsa.generate_private_key(public_exponent=65537, key_size=2048)
         for name in ("sandbox-agent", "sandbox-runs", "yabanci")}


def signer(name: str = "sandbox-agent", calls: list | None = None):
    """Kasanın transit imzasının yerine: `kid` = <anahtar>-v1 (TransitSigner biçimi)."""
    async def sign(claims: dict) -> str:
        if calls is not None:
            calls.append(claims)
        return jwt.encode(claims, _KEYS[name], algorithm="RS256", headers={"kid": f"{name}-v1"})
    return sign


def jwks(*names: str) -> dict:
    keys = []
    for n in names or ("sandbox-agent", "sandbox-runs"):
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(_KEYS[n].public_key()))
        keys.append({**jwk, "kid": f"{n}-v1", "alg": "RS256", "use": "sig"})
    return {"keys": keys}


def verifier() -> JobTokenVerifier:
    return JobTokenVerifier(jwks(), AUD, frozenset({"sandbox-agent", "sandbox-runs"}))


def jobs(name: str = "sandbox-agent", **kw) -> JobTokens:
    return JobTokens(signer(name, kw.pop("calls", None)), name, AUD, **kw)


async def test_signed_token_carries_tenant_for_its_audience_and_signer_only():
    v = verifier()
    assert v.verify(await jobs().for_tenant(TENANT)) == TENANT
    assert v.verify(await jobs("sandbox-runs").for_tenant(OTHER)) == OTHER
    now = int(time.time())
    base = {"iss": "sandbox-agent", "aud": AUD, "tid": str(TENANT), "iat": now, "exp": now + 300}
    sign = signer()
    assert v.verify(await sign({**base, "exp": now - 1})) is None                        # süresi doldu
    assert v.verify(await sign({**base, "aud": "rag-service"})) is None                  # başka hedef
    assert v.verify(await sign({**base, "iss": "sandbox-runs"})) is None                 # anahtar başka çağıranın
    assert v.verify(await signer("yabanci")({**base, "iss": "yabanci"})) is None         # bilinmeyen anahtar
    forged = jwt.encode(base, "k" * 32, algorithm="HS256", headers={"kid": "sandbox-agent-v1"})
    assert v.verify(forged) is None and v.verify("") is None and v.verify(None) is None and v.verify("cop") is None


async def test_token_cached_per_tenant_until_near_expiry():
    calls, clock = [], [1000.0]
    j = jobs(calls=calls, clock=lambda: clock[0])
    first = await j.for_tenant(TENANT)
    assert await j.for_tenant(TENANT) == first and len(calls) == 1                       # kasaya her çağrıda gidilmez
    await j.for_tenant(OTHER)
    clock[0] += 250                                                                      # 50 sn kaldı → yenilenir
    assert await j.for_tenant(TENANT) != first and len(calls) == 3
