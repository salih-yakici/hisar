"""Kurum bildirimi (SG F0.2): çağıran servis isteğin hangi kurum adına olduğunu kısa ömürlü, imzalı bir belirteçle
bildirir; iç uç kurumu istek gövdesinden değil bundan okur.

Belirteç = JWT (HS256, PyJWT): `tid` kurum, `aud` hedef servis, `exp` birkaç dakika. Anahtar servis belirtecinden ayrı
(paylaşılan belirteç sızsa da başka kurum adına istek üretilemez); yalnızca imzalayan ve doğrulayan servislerde durur.
F2'de yerini Keycloak'ın imzaladığı kurum belirteci alır (docs/planlar/SG.md).
"""
from __future__ import annotations

import time
from uuid import UUID

import jwt

TENANT_ASSERTION_HEADER = "x-hisar-tenant"
TTL_S = 300
MIN_KEY_LEN = 32
_ALG = "HS256"


def sign(key: str, tenant_id: UUID, audience: str, now: float | None = None, ttl_s: int = TTL_S) -> str:
    issued = int(now if now is not None else time.time())
    return jwt.encode({"tid": str(tenant_id), "aud": audience, "iat": issued, "exp": issued + ttl_s}, key,
                      algorithm=_ALG)


def verify(key: str, token: str, audience: str) -> UUID | None:
    """Geçerli imza, süre ve hedef → kurum; aksi hâlde None (nedeni çağırana söylenmez)."""
    if not token:
        return None
    try:
        claims = jwt.decode(token, key, algorithms=[_ALG], audience=audience, options={"require": ["exp", "tid"]})
        return UUID(str(claims["tid"]))
    except (jwt.PyJWTError, ValueError):
        return None
