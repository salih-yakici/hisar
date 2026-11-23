"""Keycloak JWKS önbelleği (DZ4 §F, §G): realm başına anahtar kümesi, bilinmeyen `kid`'de bir kez yenileme.

pyjwt'nin `PyJWKClient`'i senkron `urllib` ile çeker (async süreçte döngüyü bloklar) ve tek adres bilir; burada
realm kurum başına ayrı ve JWKS iç (arka kanal) adresten alınır. Çekme httpx async, ayrıştırma pyjwt
`PyJWKSet.from_dict`. Yenileme `MIN_REFRESH_S`'den sık değil: bilinmeyen kid ile Keycloak'a yük bindirilmesin
(security Y6)."""
from __future__ import annotations

import time
from collections.abc import Callable
from http import HTTPStatus

import httpx
import jwt

from hisar_core.errors import AppError, Shared

MIN_REFRESH_S = 30.0


class JwksCache:
    """`certs_url(realm)`: JWKS adresi. `realm_may_vanish`: realm'in 404'ü "anahtar yok" sayılır (silinmiş kurum;
    belirteç geçersiz), yoksa kimlik sağlayıcısı arızası. Ulaşılamazsa `AppError(identity_unavailable)`."""

    def __init__(self, client: httpx.AsyncClient, certs_url: Callable[[str], str], *,
                 realm_may_vanish: bool = False) -> None:
        self._client, self._url, self._may_vanish = client, certs_url, realm_may_vanish
        self._sets: dict[str, tuple[jwt.PyJWKSet, float]] = {}

    async def key(self, realm: str, kid: str | None) -> jwt.PyJWK | None:
        """`kid`'in anahtarı; yoksa (yakın zamanda yenilenmiş kümede de) None."""
        cached = self._sets.get(realm)
        for refresh in (False, True):
            if refresh and cached and time.monotonic() - cached[1] < MIN_REFRESH_S:
                break                     # yakın zamanda yenilendi: bilinmeyen kid → yok
            if cached is None or refresh:
                fetched = await self._fetch(realm)
                if fetched is None:
                    return None           # realm yok: önbelleğe yazılmaz (yeni açılan kurum hemen tanınır)
                cached = (fetched, time.monotonic())
                self._sets[realm] = cached
            for k in cached[0].keys:
                if k.key_id == kid:
                    return k
        return None

    async def _fetch(self, realm: str) -> jwt.PyJWKSet | None:
        try:
            r = await self._client.get(self._url(realm))
        except httpx.HTTPError as exc:
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE) from exc
        if r.status_code == HTTPStatus.NOT_FOUND and self._may_vanish:
            return None
        if r.status_code != HTTPStatus.OK:
            raise AppError.shared(Shared.IDENTITY_UNAVAILABLE)
        return jwt.PyJWKSet.from_dict(r.json())
