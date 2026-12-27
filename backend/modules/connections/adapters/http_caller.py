"""ApiCaller'ın httpx uygulaması (ADR-051): bütün istekler çıkış vekilinden (mcp-egress: iç / özel adres yok, yalnızca
443 — geliştirmede demo sunucu). Yönlendirme izlenmez; yanıt boyutu ve süresi sınırlı; ortamdaki vekil ayarına
güvenilmez (`trust_env=False`), vekil açıkça verilir."""
from __future__ import annotations

import base64
from http import HTTPStatus
from urllib.parse import urlsplit

import httpx

from hisar_core.errors import AppError
from modules.connections.domain.api_tools import Request
from modules.connections.ports import ApiResponse, ApiTarget, NoReplyError

USER_AGENT = "Hisar-API-Bridge/1"
SPEC_FETCH_TIMEOUT_S = 20.0       # OpenAPI belgesinin adresten indirilmesi


def _allowed(url: str, dev_hosts: frozenset[str]) -> bool:
    parts = urlsplit(url)
    return parts.scheme == "https" or (parts.scheme == "http" and parts.hostname in dev_hosts)


class HttpApiCaller:
    def __init__(self, client: httpx.AsyncClient, dev_hosts: frozenset[str] = frozenset()) -> None:
        self._client, self._dev = client, dev_hosts

    async def send(self, request: Request, target: ApiTarget, timeout_s: float, max_bytes: int) -> ApiResponse:
        if not _allowed(request.url, self._dev):
            raise AppError("api_call_invalid", 422, "Yalnızca https adreslere istek gider")
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json, text/plain;q=0.9, */*;q=0.1"}
        query = list(request.query)
        if target.auth == "bearer" and target.secret:
            headers["Authorization"] = f"Bearer {target.secret}"
        elif target.auth == "api_key_header" and target.secret and target.auth_name:
            headers[target.auth_name] = target.secret
        elif target.auth == "api_key_query" and target.secret and target.auth_name:
            query.append((target.auth_name, target.secret))
        elif target.auth == "basic" and target.secret:
            headers["Authorization"] = "Basic " + base64.b64encode(target.secret.encode()).decode()
        try:
            async with self._client.stream(request.method, request.url, params=tuple(query) or None, headers=headers,
                                           json=request.json, timeout=timeout_s, follow_redirects=False) as r:
                body = await _read(r, max_bytes)
                return ApiResponse(r.status_code, r.headers.get("content-type", ""), body)
        except (httpx.ConnectTimeout, httpx.PoolTimeout):
            raise AppError("api_timeout", 504, f"{timeout_s:.0f} sn içinde bağlantı kurulamadı") from None
        except (httpx.ConnectError, httpx.ProxyError):
            raise AppError("api_unreachable", 502, "bağlantı kurulamadı") from None
        except httpx.TimeoutException:                       # bundan sonrası: istek (kısmen de olsa) gitmiş olabilir
            raise NoReplyError("api_timeout", 504, f"{timeout_s:.0f} sn içinde yanıt yok") from None
        except httpx.HTTPError:
            raise NoReplyError("api_unreachable", 502, "bağlantı yanıt gelmeden koptu") from None

    async def fetch(self, url: str, max_bytes: int) -> bytes:
        if not _allowed(url, self._dev):
            raise AppError("api_spec_fetch_failed", 422, "Spec adresi https olmalı")
        try:
            async with self._client.stream("GET", url, headers={"User-Agent": USER_AGENT}, timeout=SPEC_FETCH_TIMEOUT_S,
                                           follow_redirects=False) as r:
                if r.status_code != HTTPStatus.OK:
                    raise AppError("api_spec_fetch_failed", 422, f"Spec indirilemedi (HTTP {r.status_code})")
                return await _read(r, max_bytes)
        except httpx.HTTPError:
            raise AppError("api_spec_fetch_failed", 422, "Spec adresine ulaşılamadı") from None


async def _read(r: httpx.Response, max_bytes: int) -> bytes:
    out = bytearray()
    async for chunk in r.aiter_bytes():
        out += chunk
        if len(out) >= max_bytes:
            return bytes(out[:max_bytes])
    return bytes(out)
