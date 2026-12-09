"""guard-service iç uçlarının ortak HTTP taşıması (B3; `http_checks`, `http_status`): servis belirteci, aktarılan hata
kodları (ADR-095); servise ulaşılamazsa ya da yanıt kullanılamazsa `GuardServiceUnavailableError` (bileşim kendi koduna
çevirir). Gövde ve yanıt loglanmaz (metin, kural değeri; ADR-019 madde 5)."""
from __future__ import annotations

from collections.abc import Mapping

import httpx

from hisar_core.errors import relay
from hisar_core.json_values import is_object
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.guard.contract import GuardServiceUnavailableError

# guard-service'in aktarılan kodları; gerisi `GuardServiceUnavailableError`
GUARD_ERRORS = {"guard_profile_not_found": 404, "guard_text_too_long": 422, "validation_error": 422}
UNAVAILABLE = "guard_service_unavailable"


class HttpGuardTransport:
    def __init__(self, client: httpx.AsyncClient, base_url: str, service_token: str, *, timeout_s: float) -> None:
        self._client, self._base, self._token, self._timeout = client, base_url.rstrip("/"), service_token, timeout_s

    async def request(self, method: str, path: str, *, headers: Mapping[str, str] | None = None,
                      params: Mapping[str, str] | None = None, body: object = None) -> object:
        try:
            r = await self._client.request(method, f"{self._base}{path}", json=body, params=params,
                                           timeout=self._timeout,
                                           headers={SERVICE_TOKEN_HEADER: self._token, **(headers or {})})
        except httpx.HTTPError:
            raise GuardServiceUnavailableError("guard-service erişilemedi") from None
        data = _json(r)
        if r.is_error:
            error = data.get("error") if is_object(data) else None
            if is_object(error) and error.get("code") in GUARD_ERRORS:
                raise relay(r.status_code, data, UNAVAILABLE, GUARD_ERRORS)
            raise GuardServiceUnavailableError(f"guard-service HTTP {r.status_code}")
        return data


def _json(r: httpx.Response) -> object:
    try:
        return r.json()
    except ValueError:
        return None
