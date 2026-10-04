"""KeyVerifier ve ModelGateway'in LiteLLM uygulaması (ADR-009).

Bu modülde servis anahtarı alanı YOKTUR: her istek, doğrulanmış müşteri
anahtarıyla yapılır. Master key okunmaz (05-litellm-gateway.md kural 3).
"""
import json
import re
from collections.abc import AsyncIterator
from uuid import UUID

import httpx

from agent_service.domain.caller import CallerKey
from hisar_core.errors import AppError

_UNAVAILABLE = ("gateway_unavailable", 502, "Model gateway'i yanıt vermiyor")
_GROUP = re.compile(r"[a-z0-9][a-z0-9_-]{0,40}")


class LiteLLMKeyVerifier:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def verify(self, key: str) -> CallerKey:
        """Anahtarı LiteLLM'e kendisiyle sorar; kendi doğrulama mantığımız yok."""
        r = await _send(self._client, self._client.build_request("GET", "/key/info", headers=_auth(key)))
        if r.status_code in (401, 403, 404):
            raise AppError("invalid_api_key", 401, "API anahtarı geçersiz")
        _raise_for_status(r)

        info = r.json().get("info") or {}
        if info.get("blocked"):
            raise AppError("invalid_api_key", 401, "API anahtarı engellenmiş")
        try:
            tenant_id = UUID(str((info.get("metadata") or {}).get("tenant_id")))
        except ValueError:
            raise AppError("key_not_bound_to_tenant", 403, "Anahtar bir kiracıya bağlı değil") from None
        meta = info.get("metadata") or {}
        purpose = _purpose(meta.get("purpose"))
        embed = meta.get("embed") if purpose == "embed" and isinstance(meta.get("embed"), dict) else {}
        assistant = embed.get("assistant") if isinstance(embed.get("assistant"), str) else None
        if purpose == "embed" and not assistant:        # bozuk gömme anahtarı hiçbir şey çağırmaz
            raise AppError("invalid_api_key", 401, "API anahtarı geçersiz")
        return CallerKey(key=key, tenant_id=tenant_id, alias=info.get("key_alias"), team_id=info.get("team_id"),
                         user_groups=_groups(meta.get("user_groups")), purpose=purpose,
                         embed_assistant=assistant, embed_restricted=embed.get("restricted") is True)


def _groups(raw: object) -> tuple[str, ...]:
    """metadata.user_groups yalnızca master key'le yazılır (portal sohbet anahtarı); biçim yine denetlenir."""
    if not isinstance(raw, list):
        return ()
    return tuple(g for g in raw if isinstance(g, str) and _GROUP.fullmatch(g))[:20]


def _purpose(raw: object) -> str | None:
    return raw if raw in ("portal-chat", "embed") else None


class LiteLLMGateway:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def complete(self, caller: CallerKey, body: dict) -> dict:
        r = await _send(self._client, self._chat_request(caller, body))
        _raise_for_status(r)
        return r.json()

    async def open_stream(self, caller: CallerKey, body: dict) -> AsyncIterator[bytes]:
        r = await _send(self._client, self._chat_request(caller, body), stream=True)
        if r.status_code != 200:
            await r.aread()
            await r.aclose()
            _raise_for_status(r)
        return _relay(r)

    async def stream_chat(self, caller: CallerKey, body: dict) -> AsyncIterator[dict]:
        """Model akışı ayrıştırılmış parçalar olarak (ajan döngüsü metni yazıldıkça iletir)."""
        stream = await self.open_stream(caller, {**body, "stream": True, "stream_options": {"include_usage": True}})
        return _chunks(stream)

    def _chat_request(self, caller: CallerKey, body: dict) -> httpx.Request:
        return self._client.build_request("POST", "/v1/chat/completions", json=body, headers=_auth(caller.key))


async def _send(client: httpx.AsyncClient, request: httpx.Request, stream: bool = False) -> httpx.Response:
    try:
        return await client.send(request, stream=stream)
    except httpx.HTTPError as exc:
        raise AppError(*_UNAVAILABLE) from exc


def _raise_for_status(r: httpx.Response) -> None:
    """LiteLLM yanıtı → AppError. Eşlemenin tek yeri (docs/03 hata kodları)."""
    if r.status_code == 200:
        return
    if r.status_code == 429:
        raise AppError("quota_exceeded", 429, "Bütçe veya hız sınırı aşıldı")
    if r.status_code >= 500:
        raise AppError(*_UNAVAILABLE)
    blocked = _guardrail_block(r)
    if blocked is not None:
        suffix = f" ({blocked})" if blocked else ""
        raise AppError("content_blocked", 400, f"İleti kurumun koruma kuralına takıldı{suffix}")
    # Ham LiteLLM mesajı müşteriye aktarılmaz: takım, bütçe, iç model adı sızabilir (security Ö9)
    raise AppError("gateway_rejected", r.status_code, "İstek model geçidi tarafından reddedildi")


async def _relay(r: httpx.Response) -> AsyncIterator[bytes]:
    try:
        async for chunk in r.aiter_raw():
            yield chunk
    finally:
        await r.aclose()


async def _chunks(stream: AsyncIterator[bytes]) -> AsyncIterator[dict]:
    """SSE baytları → JSON parçalar. Akış ortasındaki hata (ör. çıktı koruma kuralı) AppError olur."""
    buffer = b""
    async for raw in stream:
        buffer += raw
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            line = line.strip()
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                return
            try:
                chunk = json.loads(data)
            except ValueError:
                continue
            if isinstance(chunk, dict) and chunk.get("error"):
                message = str((chunk["error"] or {}).get("message", "")) if isinstance(chunk["error"], dict) else ""
                if message.startswith("Content blocked"):
                    raise AppError("content_blocked", 400, "İleti kurumun koruma kuralına takıldı")
                raise AppError("gateway_rejected", 502, "Model akışı yarıda kesildi")
            yield chunk


def _auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def _guardrail_block(r: httpx.Response) -> str | None:
    """Koruma kuralı engeli (ADR-019): LiteLLM içerik filtresi 400 "Content blocked". Desen etiketi
    (TCKN, IBAN…) döner; kelime engelinde boş — kurumun gizli kelimesi yanıta yazılmaz."""
    if r.status_code != 400:
        return None
    try:
        error = r.json().get("error") or {}
    except ValueError:
        return None
    if not str(error.get("message", "")).startswith("Content blocked"):
        return None
    pattern = str((error.get("provider_specific_fields") or {}).get("pattern") or "")
    return pattern.upper() if re.fullmatch(r"[A-Za-z0-9_]{1,24}", pattern) else ""
