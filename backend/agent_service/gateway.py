"""LiteLLM ile konuşan tek yer. ADR-009: tüm model çağrıları müşterinin anahtarıyla.

Bu modülde servis anahtarı alanı YOKTUR. Model çağrısı yapmanın tek yolu,
`verify()` ile doğrulanmış bir `CallerKey`'e bağlı `ScopedGateway` almaktır.
"""
from collections.abc import AsyncIterator
from dataclasses import dataclass
from uuid import UUID

import httpx

from hisar_core.errors import AppError


@dataclass(frozen=True)
class CallerKey:
    key: str
    tenant_id: UUID
    alias: str | None

    def __repr__(self) -> str:  # anahtar loglara/izlere sızmasın
        return f"CallerKey(tenant_id={self.tenant_id}, alias={self.alias!r})"


def _raise_for_upstream(status: int, detail: str) -> None:
    if status == 429:
        raise AppError("quota_exceeded", 429, "Bütçe veya hız sınırı aşıldı")
    if status >= 500:
        raise AppError("gateway_unavailable", 502, "Model gateway'i yanıt vermiyor")
    raise AppError("gateway_rejected", status, detail or "Gateway isteği reddetti")


def _upstream_message(response: httpx.Response) -> str:
    try:
        err = response.json().get("error", {})
        return str(err.get("message", "")) if isinstance(err, dict) else str(err)
    except ValueError:
        return ""


class Gateway:
    def __init__(self, client: httpx.AsyncClient) -> None:
        # client.base_url = LITELLM_BASE_URL; Authorization başlığı istek başına verilir
        self._client = client

    async def verify(self, key: str) -> CallerKey:
        """Anahtarı LiteLLM'e kendisiyle sorar; kendi doğrulama mantığımız yok (ADR-009)."""
        try:
            r = await self._client.get("/key/info", headers=_auth(key))
        except httpx.HTTPError as exc:
            raise AppError("gateway_unavailable", 502, "Model gateway'i yanıt vermiyor") from exc
        if r.status_code in (401, 403, 404):
            raise AppError("invalid_api_key", 401, "API anahtarı geçersiz")
        if r.status_code != 200:
            _raise_for_upstream(r.status_code, _upstream_message(r))

        info = r.json().get("info") or {}
        if info.get("blocked"):
            raise AppError("invalid_api_key", 401, "API anahtarı engellenmiş")
        try:
            tenant_id = UUID(str((info.get("metadata") or {}).get("tenant_id")))
        except ValueError:
            raise AppError("key_not_bound_to_tenant", 403, "Anahtar bir kiracıya bağlı değil") from None
        return CallerKey(key=key, tenant_id=tenant_id, alias=info.get("key_alias"))

    def scoped(self, caller: CallerKey) -> "ScopedGateway":
        return ScopedGateway(self._client, caller)


class ScopedGateway:
    """Tek bir müşteri anahtarına bağlı model istemcisi. Ajan döngüsü (1.5) de bunu kullanır."""

    def __init__(self, client: httpx.AsyncClient, caller: CallerKey) -> None:
        self._client, self.caller = client, caller

    async def chat(self, body: dict) -> dict:
        try:
            r = await self._client.post("/v1/chat/completions", json=body, headers=_auth(self.caller.key))
        except httpx.HTTPError as exc:
            raise AppError("gateway_unavailable", 502, "Model gateway'i yanıt vermiyor") from exc
        if r.status_code != 200:
            _raise_for_upstream(r.status_code, _upstream_message(r))
        return r.json()

    async def open_stream(self, body: dict) -> AsyncIterator[bytes]:
        """Akışı açar; hata durumu AKIŞ BAŞLAMADAN AppError olarak yükselir."""
        request = self._client.build_request(
            "POST", "/v1/chat/completions", json=body, headers=_auth(self.caller.key)
        )
        try:
            r = await self._client.send(request, stream=True)
        except httpx.HTTPError as exc:
            raise AppError("gateway_unavailable", 502, "Model gateway'i yanıt vermiyor") from exc
        if r.status_code != 200:
            await r.aread()
            await r.aclose()
            _raise_for_upstream(r.status_code, _upstream_message(r))
        return _relay(r)


async def _relay(r: httpx.Response) -> AsyncIterator[bytes]:
    try:
        async for chunk in r.aiter_raw():
            yield chunk
    finally:
        await r.aclose()


def _auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}
