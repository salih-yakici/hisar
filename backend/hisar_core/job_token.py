"""İş belirteci (SG F2 K3; TL 2026-11-19 "kasada imzalı iş belirteci"): çağıran servis isteğin hangi kurum adına
olduğunu kasada imzalanmış kısa ömürlü belirteçle bildirir; iç uç kurumu gövdeden değil bundan okur.

Belirteç = JWT (RS256): `tid` kurum, isteğe bağlı ek iddialar (KS koruma belirteci: `profile`, `semantic`),
`iss` imzalayan anahtarın adı (çağıran başına ayrı kasa anahtarı:
`sandbox-agent`, `sandbox-runs`), `aud` hedef servis, `exp` 5 dk. Özel anahtar kasadan çıkmaz (transit `sign`), her
imza kasanın denetim kaydına düşer; doğrulayan yalnızca açık anahtarları (JWKS) taşır, imza üretemez. HS256 ortak sırrın
(SG F0.2) yerine geçti. Bilinçli sınır: imzalayabilen servis ele geçerse her kurum adına imzalayabilir (F3, iş yükü
kimliği).
"""
from __future__ import annotations

import time
from collections.abc import Awaitable, Callable, Mapping
from typing import Any
from uuid import UUID

import jwt

from hisar_core.org_token import JWT_ALGORITHMS

JOB_TOKEN_HEADER = "x-hisar-job-token"
TTL_S = 300
REUSE_MARGIN_S = 60          # bitmesine bundan az kalan belirteç yeniden imzalanır (yolda düşmesin)
_RESERVED = frozenset({"iss", "aud", "tid", "iat", "exp", "nbf", "sub", "jti"})
Claim = str | bool


class JobTokens:
    """İmzalayan taraf: (kurum, ek iddialar) başına belirteç süresince önbellekte (her iç çağrıda kasaya gidilmez)."""

    def __init__(self, sign: Callable[[dict[str, Any]], Awaitable[str]], issuer: str, audience: str, ttl_s: int = TTL_S,
                 clock: Callable[[], float] = time.time) -> None:
        self._sign, self._issuer, self._audience, self._ttl, self._clock = sign, issuer, audience, ttl_s, clock
        self._cache: dict[tuple[UUID, frozenset[tuple[str, Claim]]], tuple[str, float]] = {}

    async def for_tenant(self, tenant_id: UUID, claims: Mapping[str, Claim] | None = None) -> str:
        """`claims`: belirtece eklenen iddialar; ayrılmış adlar (`_RESERVED`: standart JWT alanları ve `tid`)
        yazılamaz."""
        extra = dict(claims or {})
        if _RESERVED & extra.keys():
            raise ValueError(f"ayrılmış iddia: {sorted(_RESERVED & extra.keys())}")
        now = self._clock()
        key = (tenant_id, frozenset(extra.items()))
        cached = self._cache.get(key)
        if cached and cached[1] - now > REUSE_MARGIN_S:
            return cached[0]
        issued = int(now)
        token = await self._sign({**extra, "iss": self._issuer, "aud": self._audience, "tid": str(tenant_id),
                                  "iat": issued, "exp": issued + self._ttl})
        self._cache[key] = (token, issued + self._ttl)
        return token


class JobTokenVerifier:
    """Doğrulayan taraf: açık anahtarlar (kasadan çıkarılmış JWKS); `kid` imzalayan anahtarın adını taşır ve `iss`
    ile aynı olmalı (bir anahtarın imzası başka çağıran adına geçmez)."""

    def __init__(self, jwks: dict[str, Any], audience: str, issuers: frozenset[str]) -> None:
        self._audience, self._issuers = audience, issuers
        self._keys = {k.key_id: k for k in jwt.PyJWKSet.from_dict(jwks).keys} if jwks.get("keys") else {}

    def verify(self, token: str | None, issuer: str | None = None) -> UUID | None:
        """Geçerli imza, süre, hedef ve imzalayan → kurum; aksi hâlde None (nedeni çağırana söylenmez). `issuer`
        verilirse belirteci yalnızca o anahtar imzalamış olmalı (servis belirtecinin sahibiyle eşleşme)."""
        verified = self.verify_claims(token, issuer)
        return verified[0] if verified else None

    def verify_claims(self, token: str | None, issuer: str | None = None) -> tuple[UUID, dict[str, Claim]] | None:
        """`verify` gibi; geçerliyse kurum ve ek iddialar (yalnızca metin ve mantıksal değerler; ayrılmışlar hariç)."""
        if not token:
            return None
        try:
            kid = jwt.get_unverified_header(token).get("kid") or ""
            key = self._keys.get(kid)
            if key is None:
                return None
            claims = jwt.decode(token, key.key, algorithms=JWT_ALGORITHMS, audience=self._audience,
                                options={"require": ["exp", "iat", "iss", "tid"]})
            if claims["iss"] not in self._issuers or kid.rsplit("-v", 1)[0] != claims["iss"]:
                return None
            if issuer is not None and claims["iss"] != issuer:
                return None
            extra = {k: v for k, v in claims.items() if k not in _RESERVED and isinstance(v, str | bool)}
            return UUID(str(claims["tid"])), extra
        except (jwt.PyJWTError, ValueError):
            return None
