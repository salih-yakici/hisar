"""ModelGateway'in LiteLLM uygulaması (ADR-009). Anahtar doğrulama platform sözleşmesinde (`ApiKeys`, M2).

Bu modülde servis anahtarı alanı YOKTUR: her istek, doğrulanmış müşteri
anahtarıyla yapılır. Master key okunmaz (05-litellm-gateway.md kural 3).

Asistan çalıştırmasının model çağrısı imzalı koruma belirteci taşır (KS, ADR-104; `x-hisar-guard-token`): profil ve
anlamsal denetim çağıranın koruma seçiminden (`CallerKey.guard`), imza kasada (`guard-agent` / `guard-runs`).
"""
import json
import logging
import re
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from http import HTTPStatus
from typing import Any, NoReturn
from uuid import UUID

import httpx

from hisar_core.crypto import CryptoError
from hisar_core.errors import AppError, Shared
from hisar_core.gateway_errors import CONTEXT_HINT, block_error, raise_for_status, send
from hisar_core.headers import GUARD_TOKEN_HEADER
from hisar_core.json_values import as_array, as_object, is_object
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.guard_args import ToolArgsGuard

log = logging.getLogger("hisar.agent")
# (kurum, iddialar) → imzalı koruma belirteci (`JobTokens.for_tenant`; süresince önbellekte, bitmeden yenilenir)
GuardTokenFor = Callable[[UUID, Mapping[str, str | bool]], Awaitable[str]]


class LiteLLMGateway:
    def __init__(self, client: httpx.AsyncClient, guard_token: GuardTokenFor | None = None) -> None:
        """`guard_token`: koruma belirteci imzalayıcısı (kasa yoksa None: belirteç gitmez, geçit kurum varsayılanını
        uygular)."""
        self._client, self._guard_token = client, guard_token

    async def complete(self, caller: CallerKey, body: dict[str, Any]) -> dict[str, Any]:
        r = await send(self._client, await self._chat_request(caller, body))
        _raise_for_status(r)
        data = r.json()
        _raise_if_synthetic_block(data)
        return data

    async def open_stream(self, caller: CallerKey, body: dict[str, Any], *,
                          tool_args: ToolArgsGuard | None = None) -> AsyncIterator[bytes]:
        r = await send(self._client, await self._chat_request(caller, body), stream=True)
        if r.status_code != HTTPStatus.OK:
            await r.aread()
            await r.aclose()
            _raise_for_status(r)
        stream = await _relay_checked(r)
        return _guard_tool_calls(stream, tool_args) if tool_args is not None else stream

    async def stream_chat(self, caller: CallerKey, body: dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
        """Model akışı ayrıştırılmış parçalar olarak (ajan döngüsü metni yazıldıkça iletir)."""
        stream = await self.open_stream(caller, {**body, "stream": True, "stream_options": {"include_usage": True}})
        return _chunks(stream)

    async def embed(self, caller: CallerKey, model: str, text: str) -> list[float]:
        """Araç seçimi (ADR-048): sorgu gömmesi müşterinin anahtarıyla (harcama kiracıya, ANAYASA §7.6)."""
        request = self._client.build_request("POST", "/v1/embeddings", json={"model": model, "input": [text[:2000]]},
                                             headers=_auth(caller.key))
        r = await send(self._client, request)
        _raise_for_status(r)
        return list(r.json()["data"][0]["embedding"])

    async def _chat_request(self, caller: CallerKey, body: dict[str, Any]) -> httpx.Request:
        return self._client.build_request("POST", "/v1/chat/completions", json=body,
                                          headers=_auth(caller.key) | await self._guard_header(caller))

    async def _guard_header(self, caller: CallerKey) -> dict[str, str]:
        """Asistan çağrısında koruma belirteci; düz model çağrısında (seçim yok) hiç. İmzalanamazsa (kasa erişilemez)
        çağrı belirteçsiz sürer, geçit kurum varsayılanını uygular (K3: koruma çalışmayı durdurmaz)."""
        if caller.guard is None or self._guard_token is None:
            return {}
        try:
            return {GUARD_TOKEN_HEADER: await self._guard_token(caller.tenant_id, caller.guard.claims())}
        except CryptoError:
            log.warning("guard.token_unsigned", exc_info=True)
            return {}


def _raise_for_status(r: httpx.Response) -> None:
    """Geçidin 401 / 403'ü: kurumun bu modele erişim izni yok (tek eşleme: hisar_core.gateway_errors)."""
    raise_for_status(r, denied=Shared.CHAT_MODEL_NOT_ALLOWED)


# Sağlama koruyucusu (ADR-025 › 1, `custom_code`) istek tarafında engelleyince LiteLLM hata değil 200 + sentetik
# cevap döner; içerik gerekçedir. Gerekçeyi içerik filtresiyle aynı biçimde yazarız ("Content blocked: TCKN") ve
# burada 400 content_blocked'a çeviririz — müşteri iki koruyucuda aynı hatayı görür. Ölçüldü (LiteLLM 1.103):
# tek seferlik yanıtta `finish_reason: content_filter`, akışta "stop" (kaybolur) — akışta işaret, cevabın
# TAMAMININ bu metin olmasıdır. Modele bu cümleyi aynen yazdıran kullanıcı yalnızca kendi oturumunda hata görür.
_SYNTHETIC = re.compile(r"Content blocked: ([A-Z0-9_]{1,24})")


def _raise_if_synthetic_block(data: dict[str, Any]) -> None:
    choices = as_array(data.get("choices")) if is_object(data) else []
    if not choices or not is_object(first := choices[0]) or first.get("finish_reason") != "content_filter":
        return
    message = as_object(first.get("message") or first.get("delta"))
    m = _SYNTHETIC.fullmatch(str(message.get("content") or ""))
    raise block_error(m.group(1) if m else "")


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
            done, events, marked, finish = _scan(head, events, marked=marked)
            if finish and marked:
                raise block_error(marked if isinstance(marked, str) else "")
            if done:
                break
    except BaseException:
        await r.aclose()
        raise
    return _relay(head, raw, r)


def _scan(head: bytes, seen: int, *, marked: bool | str) -> tuple[bool, int, bool | str, str | None]:
    """Tamamlanmış SSE olaylarını sırayla inceler. Döner: (karar verildi, incelenen olay sayısı, işaret, bitiş)."""
    complete = head.split(b"\n\n")[:-1]
    finish: str | None = None
    for event in complete[seen:]:
        seen += 1
        data = event.strip()
        if not data.startswith(b"data:"):
            continue
        data = data[5:].strip()
        if data == b"[DONE]":
            return True, seen, marked, finish
        try:
            choices: list[Any] = json.loads(data).get("choices") or [{}]
            choice: dict[str, Any] = choices[0]
        except (ValueError, AttributeError, IndexError):
            return True, seen, marked, finish
        delta: dict[str, Any] = choice.get("delta") or {}
        content = str(delta.get("content") or "")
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


# YAMA(TL izni: docs/denetim/2026-12-09-yama-izni-ks-arac-argumani.md) — kaldırma en geç 2027-03-31 ya da LiteLLM
# cevaptaki araç argümanını dönüştürdüğünde (geçit yoluna taşınır). Yalnızca düz model geçişi
# (`ChatService._passthrough` `tool_args` verir); asistan yolu `GuardArgs` ara katmanında.
_EVENT_END = b"\n\n"
_BLOCK_FRAME = {"type": "None", "param": "None", "code": "400"}      # geçidin akış ortası engel çerçevesiyle aynı biçim


async def _guard_tool_calls(stream: AsyncIterator[bytes], check: ToolArgsGuard) -> AsyncIterator[bytes]:
    """Akışta araç çağrısı parçaları (`delta.tool_calls`) cevap (`choices[].index`) başına argüman tamamlanana kadar
    (o cevabın `finish_reason`'ı, `[DONE]` ya da akış sonu) bekletilir, argüman denetlenip o cevabın bütün çağrıları
    tek olayda (çağrı `index`'leri korunur, `finish_reason: null`) iletilir; metin ve diğer olaylar beklemeden aynen
    (araçsız akışın baytları değişmez). ENGEL'de bekletilenler düşer, `Content blocked: <ETİKET>` hata çerçevesiyle
    akış biter (`[DONE]` yok). Üst akışın hata olayı bekletileni düşürüp aynen geçer. İç akış her durumda kapanır
    (engel, istemcinin kopması)."""
    pending = b""
    held: dict[int, dict[int, dict[str, Any]]] = {}           # cevap → çağrı index → birikim
    base: dict[str, Any] = {}
    try:
        async for raw in stream:
            pending += raw
            *events, pending = pending.split(_EVENT_END)
            for event in events:
                data = _sse_data(event)
                if is_object(data) and data.get("error"):
                    held.clear()                           # üst akışın engeli / hatası: bekletilen çağrı düşer
                    yield event + _EVENT_END
                    continue
                rest = _take_tool_calls(data, held, base) if is_object(data) else None
                done = list(held) if data is _DONE else [i for i in _finished(data) if i in held] \
                    if is_object(data) else []
                for index in done:
                    flushed, blocked = _flush(index, held.pop(index), base, check)
                    if blocked is not None:
                        yield _block_frame(blocked)
                        return
                    yield flushed
                if rest is None:
                    yield event + _EVENT_END
                elif rest:
                    yield _sse(rest)
        for index in list(held):
            flushed, blocked = _flush(index, held.pop(index), base, check)
            if blocked is not None:
                yield _block_frame(blocked)
                return
            yield flushed
        if pending:
            yield pending
    finally:
        await _aclose(stream)


async def _aclose(stream: AsyncIterator[bytes]) -> None:
    close = getattr(stream, "aclose", None)
    if close is not None:
        await close()


def _block_frame(label: str) -> bytes:
    return _sse({"error": {"message": f"Content blocked: {label}", **_BLOCK_FRAME}})


def _finished(chunk: dict[str, Any]) -> list[int]:
    """Bu olayda biten cevapların `index`'leri."""
    return [_index(c.get("index")) for c in map(as_object, as_array(chunk.get("choices"))) if c.get("finish_reason")]


def _index(value: object) -> int:
    return value if isinstance(value, int) else 0


def _take_tool_calls(chunk: dict[str, Any], held: dict[int, dict[int, dict[str, Any]]],
                     base: dict[str, Any]) -> dict[str, Any] | None:
    """Olaydaki bütün cevapların araç parçalarını birikime alır; dönen: araç parçaları çıkarılmış olay (içerik, bitiş
    ya da kullanım kaldıysa) ya da `{}`. Araç parçası yoksa None (olay aynen geçer)."""
    choices = [as_object(c) for c in as_array(chunk.get("choices"))]
    if not any(as_array(as_object(c.get("delta")).get("tool_calls")) for c in choices):
        return None
    base.update({k: v for k, v in chunk.items() if k in ("id", "object", "created", "model")})
    kept: list[dict[str, Any]] = []
    for choice in choices:
        delta = as_object(choice.get("delta"))
        calls = held.setdefault(_index(choice.get("index")), {}) if delta.get("tool_calls") else {}
        for part in map(as_object, as_array(delta.get("tool_calls"))):
            call = calls.setdefault(_index(part.get("index")), {"name": "", "arguments": ""})
            for key in ("id", "type"):
                if part.get(key):
                    call[key] = part[key]
            fn = as_object(part.get("function"))
            call["name"] += str(fn.get("name") or "")
            call["arguments"] += str(fn.get("arguments") or "")
        rest = {k: v for k, v in delta.items() if k != "tool_calls" and v not in (None, "")}
        if rest or choice.get("finish_reason"):
            kept.append({**choice, "delta": rest})
    if not (kept or chunk.get("usage")):
        return {}
    return {**chunk, "choices": kept}


def _flush(choice: int, calls: dict[int, dict[str, Any]], base: dict[str, Any],
           check: ToolArgsGuard) -> tuple[bytes, str | None]:
    out: list[dict[str, Any]] = []
    for index in sorted(calls):
        call = calls[index]
        checked = check(call["arguments"])
        if checked.blocked is not None:
            return b"", checked.blocked.block_label
        out.append({"index": index, "id": call.get("id") or f"call_{index}", "type": call.get("type") or "function",
                    "function": {"name": call["name"], "arguments": str(checked.value)}})
    return _sse({**base, "choices": [{"index": choice, "delta": {"tool_calls": out}, "finish_reason": None}]}), None


def _sse(payload: dict[str, Any]) -> bytes:
    return b"data: " + json.dumps(payload, ensure_ascii=False).encode() + _EVENT_END


_DONE = object()          # SSE akışının sonu (`data: [DONE]`)


def _sse_data(line: bytes) -> Any:
    """Tek SSE satırı → JSON parça, akış sonu (`_DONE`) ya da atlanacak satır (None)."""
    line = line.strip()
    if not line.startswith(b"data:"):
        return None
    data = line[5:].strip()
    if data == b"[DONE]":
        return _DONE
    try:
        return json.loads(data)
    except ValueError:
        return None


def _raise_stream_error(error: object) -> NoReturn:
    message = str((error or {}).get("message", "")) if is_object(error) else ""
    if message.startswith("Content blocked"):
        m = _SYNTHETIC.match(message)
        raise block_error(m.group(1)) if m else AppError.shared(Shared.CONTENT_BLOCKED)
    if CONTEXT_HINT.search(message):
        raise AppError.shared(Shared.CONTEXT_TOO_LONG)
    raise AppError.shared(Shared.GATEWAY_UNAVAILABLE, "Model akışı yarıda kesildi")


async def _chunks(stream: AsyncIterator[bytes]) -> AsyncIterator[dict[str, Any]]:
    """SSE baytları → JSON parçalar. Akış ortasındaki hata (ör. çıktı koruma kuralı) AppError olur."""
    # İlk içerik işaretse bitişe kadar tutulur (sentetik engel); değilse parçalar aynen akar
    buffer, marked, first = b"", None, True
    held: list[Any] = []
    async for raw in stream:
        buffer += raw
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            chunk = _sse_data(line)
            if chunk is _DONE:
                return
            if chunk is None:
                continue
            if is_object(chunk) and chunk.get("error"):
                _raise_stream_error(chunk["error"])
            choices = as_array(chunk.get("choices")) if is_object(chunk) else []
            choice = as_object(choices[0]) if choices else {}
            delta = as_object(choice.get("delta"))
            content = str(delta.get("content") or "")
            if content:
                m = _SYNTHETIC.fullmatch(content) if first else None
                marked, first = (m.group(1) if m else None), False
            if choice.get("finish_reason") and marked is not None:
                raise block_error(marked)
            if marked is not None:
                held.append(chunk)
                continue
            for h in held:
                yield h
            held.clear()
            yield chunk


def _auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}
