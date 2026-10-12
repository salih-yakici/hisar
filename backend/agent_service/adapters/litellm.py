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
_TIMEOUT = ("model_timeout", 504, "Model zamanında yanıt vermedi")
_CONTEXT = ("context_too_long", 400, "Konuşma ve dokümanlar modelin bağlam sınırını aşıyor")
# Bağlam aşımı: LiteLLM ContextWindowExceededError, vLLM "maximum context length" (ham metin aktarılmaz)
_CONTEXT_HINT = re.compile(r"contextwindowexceeded|context length|context_length_exceeded|context window", re.I)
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
                         embed_assistant=assistant, embed_restricted=embed.get("restricted") is True,
                         user=_user(meta.get("user")) if purpose == "portal-chat" else None)


def _groups(raw: object) -> tuple[str, ...]:
    """metadata.user_groups yalnızca master key'le yazılır (portal sohbet anahtarı); biçim yine denetlenir."""
    if not isinstance(raw, list):
        return ()
    return tuple(g for g in raw if isinstance(g, str) and _GROUP.fullmatch(g))[:20]


def _user(raw: object) -> str | None:
    return raw if isinstance(raw, str) and 0 < len(raw) <= 200 else None


def _purpose(raw: object) -> str | None:
    return raw if raw in ("portal-chat", "embed") else None


class LiteLLMGateway:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def complete(self, caller: CallerKey, body: dict) -> dict:
        r = await _send(self._client, self._chat_request(caller, body))
        _raise_for_status(r)
        data = r.json()
        _raise_if_synthetic_block(data)
        return data

    async def open_stream(self, caller: CallerKey, body: dict) -> AsyncIterator[bytes]:
        r = await _send(self._client, self._chat_request(caller, body), stream=True)
        if r.status_code != 200:
            await r.aread()
            await r.aclose()
            _raise_for_status(r)
        return await _relay_checked(r)

    async def stream_chat(self, caller: CallerKey, body: dict) -> AsyncIterator[dict]:
        """Model akışı ayrıştırılmış parçalar olarak (ajan döngüsü metni yazıldıkça iletir)."""
        stream = await self.open_stream(caller, {**body, "stream": True, "stream_options": {"include_usage": True}})
        return _chunks(stream)

    async def embed(self, caller: CallerKey, model: str, text: str) -> list[float]:
        """Araç seçimi (ADR-048): sorgu gömmesi müşterinin anahtarıyla (harcama kiracıya, ANAYASA §7.6)."""
        request = self._client.build_request("POST", "/v1/embeddings", json={"model": model, "input": [text[:2000]]},
                                             headers=_auth(caller.key))
        r = await _send(self._client, request)
        _raise_for_status(r)
        return list(r.json()["data"][0]["embedding"])

    def _chat_request(self, caller: CallerKey, body: dict) -> httpx.Request:
        return self._client.build_request("POST", "/v1/chat/completions", json=body, headers=_auth(caller.key))


async def _send(client: httpx.AsyncClient, request: httpx.Request, stream: bool = False) -> httpx.Response:
    try:
        return await client.send(request, stream=stream)
    except httpx.TimeoutException as exc:
        raise AppError(*_TIMEOUT) from exc
    except httpx.HTTPError as exc:
        raise AppError(*_UNAVAILABLE) from exc


def _raise_for_status(r: httpx.Response) -> None:
    """LiteLLM yanıtı → AppError. Eşlemenin tek yeri (docs/03 hata kodları)."""
    if r.status_code == 200:
        return
    if r.status_code == 429:
        if _is_budget(r):        # takım/anahtar bütçesi (ADR-030): ham mesaj takım kimliği taşır, aktarılmaz
            raise AppError("budget_exceeded", 429, "Bütçe doldu; dönem başında yenilenir")
        raise AppError("quota_exceeded", 429, "Hız sınırı aşıldı")
    if r.status_code in (408, 504):
        raise AppError(*_TIMEOUT)
    if _CONTEXT_HINT.search(_error_text(r)):
        raise AppError(*_CONTEXT)
    if r.status_code >= 500:
        raise AppError(*_UNAVAILABLE)
    blocked = _guardrail_block(r)
    if blocked is not None:
        raise _block_error(blocked)
    # Ham LiteLLM mesajı müşteriye aktarılmaz: takım, bütçe, iç model adı sızabilir (security Ö9)
    raise AppError("gateway_rejected", r.status_code, "İstek model geçidi tarafından reddedildi")


def _block_error(label: str) -> AppError:
    """Kural etiketi (TCKN, IBAN…) `details` ile; kelime listesi engelinde etiket "word" — kurumun gizli
    kelimesi asla yazılmaz (ADR-019)."""
    suffix = f" ({label})" if label else ""
    return AppError("content_blocked", 400, f"İleti kurumun koruma kuralına takıldı{suffix}",
                    [{"field": "rule", "issue": label or "word"}])


def _error_text(r: httpx.Response) -> str:
    try:
        error = r.json().get("error") or {}
    except (ValueError, AttributeError):
        return ""
    return f"{error.get('type', '')} {error.get('message', '')}" if isinstance(error, dict) else ""


# Sağlama koruyucusu (ADR-025 › 1, `custom_code`) istek tarafında engelleyince LiteLLM hata değil 200 + sentetik
# cevap döner; içerik gerekçedir. Gerekçeyi içerik filtresiyle aynı biçimde yazarız ("Content blocked: TCKN") ve
# burada 400 content_blocked'a çeviririz — müşteri iki koruyucuda aynı hatayı görür. Ölçüldü (LiteLLM 1.103):
# tek seferlik yanıtta `finish_reason: content_filter`, akışta "stop" (kaybolur) — akışta işaret, cevabın
# TAMAMININ bu metin olmasıdır. Modele bu cümleyi aynen yazdıran kullanıcı yalnızca kendi oturumunda hata görür.
_SYNTHETIC = re.compile(r"Content blocked: ([A-Z0-9_]{1,24})")


def _raise_if_synthetic_block(data: dict) -> None:
    choices = data.get("choices") if isinstance(data, dict) else None
    if not choices or not isinstance(choices[0], dict) or choices[0].get("finish_reason") != "content_filter":
        return
    message = choices[0].get("message") or choices[0].get("delta") or {}
    m = _SYNTHETIC.fullmatch(str(message.get("content") or ""))
    raise _block_error(m.group(1) if m else "")


async def _relay_checked(r: httpx.Response) -> AsyncIterator[bytes]:
    """Sentetik engel akışı (tek içerik olayı "Content blocked: X", ardından bitiş) istemciye yanıt başlamadan
    400'e çevrilir. İçerik taşıyan ilk olay işarete uymuyorsa okunan aynen iletilir;
    gerçek akışta bu yalnızca ilk metin parçasını bekletir."""
    raw = r.aiter_raw()
    head, events, marked = b"", 0, False
    try:
        while True:
            try:
                head += await anext(raw)
            except StopAsyncIteration:
                break
            done, events, marked, finish = _scan(head, events, marked)
            if finish and marked:
                raise _block_error(marked if isinstance(marked, str) else "")
            if done:
                break
    except BaseException:
        await r.aclose()
        raise
    return _relay(head, raw, r)


def _scan(head: bytes, seen: int, marked: bool | str) -> tuple[bool, int, bool | str, str | None]:
    """Tamamlanmış SSE olaylarını sırayla inceler. Döner: (karar verildi, incelenen olay sayısı, işaret, bitiş)."""
    complete = head.split(b"\n\n")[:-1]
    finish = None
    for event in complete[seen:]:
        seen += 1
        data = event.strip()
        if not data.startswith(b"data:"):
            continue
        data = data[5:].strip()
        if data == b"[DONE]":
            return True, seen, marked, finish
        try:
            choice = (json.loads(data).get("choices") or [{}])[0]
        except (ValueError, AttributeError, IndexError):
            return True, seen, marked, finish
        content = str((choice.get("delta") or {}).get("content") or "")
        finish = choice.get("finish_reason")
        if content:
            m = None if marked else _SYNTHETIC.fullmatch(content)
            if not m:
                return True, seen, False, None                     # gerçek cevap: bekletme bitti
            marked = m.group(1)
        if finish:
            return True, seen, marked, finish
    return False, seen, marked, finish


async def _relay(head: bytes, rest: AsyncIterator[bytes], r: httpx.Response) -> AsyncIterator[bytes]:
    try:
        if head:
            yield head
        async for chunk in rest:
            yield chunk
    finally:
        await r.aclose()


async def _chunks(stream: AsyncIterator[bytes]) -> AsyncIterator[dict]:
    """SSE baytları → JSON parçalar. Akış ortasındaki hata (ör. çıktı koruma kuralı) AppError olur."""
    # İlk içerik işaretse bitişe kadar tutulur (sentetik engel); değilse parçalar aynen akar
    buffer, marked, first, held = b"", None, True, []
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
                    m = _SYNTHETIC.match(message)
                    raise _block_error(m.group(1)) if m else AppError(
                        "content_blocked", 400, "İleti kurumun koruma kuralına takıldı")
                if _CONTEXT_HINT.search(message):
                    raise AppError(*_CONTEXT)
                raise AppError("gateway_rejected", 502, "Model akışı yarıda kesildi")
            choice = ((chunk.get("choices") or [{}])[0] if isinstance(chunk, dict) else {}) or {}
            content = str((choice.get("delta") or {}).get("content") or "")
            if content:
                m = _SYNTHETIC.fullmatch(content) if first else None
                marked, first = (m.group(1) if m else None), False
            if choice.get("finish_reason") and marked is not None:
                raise _block_error(marked)
            if marked is not None:
                held.append(chunk)
                continue
            for h in held:
                yield h
            held.clear()
            yield chunk


def _auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def _is_budget(r: httpx.Response) -> bool:
    try:
        error = r.json().get("error") or {}
    except ValueError:
        return False
    return error.get("type") == "budget_exceeded" or "budget has been exceeded" in str(error.get("message", "")).lower()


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
