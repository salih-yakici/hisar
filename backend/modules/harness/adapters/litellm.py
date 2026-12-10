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

    async def open_stream(self, caller: CallerKey, body: dict[str, Any]) -> AsyncIterator[bytes]:
        r = await send(self._client, await self._chat_request(caller, body), stream=True)
        if r.status_code != HTTPStatus.OK:
            await r.aread()
            await r.aclose()
            _raise_for_status(r)
        return await _relay_checked(r)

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
# Koruma Servisi iletisinin isteğe bağlı taraf eki ("Content blocked: TCKN (input)", KSD) `block_error`'a geçer.
# Kural `hisar_core.gateway_errors` ile aynı (etiket `[A-Za-z0-9_]{1,24}`, tam eşleşme): ekin içi bilinmiyorsa yine
# engel, etiket kalır, taraf yok; ekten sonra serbest metin varsa işaret değil; kelime engelinin etiketi `word` gizli
# kelime yerine (ADR-019) → `rule=word`, ileti etiketsiz (akışsız yolla aynı ayrıntı).
_SYNTHETIC = re.compile(r"Content blocked: ([A-Za-z0-9_]{1,24})(?: \(([^()]*)\))?")
_SIDES = frozenset({"input", "output"})
_WORD = "word"
# Engel: (etiket, taraf); kelime engelinde etiket boş, taraf ek yoksa ya da bilinmiyorsa None
Block = tuple[str, str | None]


def _block(m: re.Match[str]) -> Block:
    return ("" if m.group(1) == _WORD else m.group(1)), m.group(2) if m.group(2) in _SIDES else None


def _raise_if_synthetic_block(data: dict[str, Any]) -> None:
    choices = as_array(data.get("choices")) if is_object(data) else []
    if not choices or not is_object(first := choices[0]) or first.get("finish_reason") != "content_filter":
        return
    message = as_object(first.get("message") or first.get("delta"))
    m = _SYNTHETIC.fullmatch(str(message.get("content") or ""))
    raise block_error(*_block(m)) if m else block_error("")


async def _relay_checked(r: httpx.Response) -> AsyncIterator[bytes]:
    """Sentetik engel akışı (tek içerik olayı "Content blocked: X", ardından bitiş) istemciye yanıt başlamadan
    400'e çevrilir. İçerik taşıyan ilk olay işarete uymuyorsa okunan aynen iletilir;
    gerçek akışta bu yalnızca ilk metin parçasını bekletir."""
    raw = r.aiter_raw()
    head, events, marked = b"", 0, None
    try:
        while True:
            try:
                head += await anext(raw)
            except StopAsyncIteration:
                break
            done, events, marked, finish = _scan(head, events, marked=marked)
            if finish and marked:
                raise block_error(*marked)
            if done:
                break
    except BaseException:
        await r.aclose()
        raise
    return _relay(head, raw, r)


def _scan(head: bytes, seen: int, *, marked: Block | None) -> tuple[bool, int, Block | None, str | None]:
    """Tamamlanmış SSE olaylarını sırayla inceler. Döner: (karar verildi, incelenen olay sayısı, işaret (engel ya da
    None), bitiş)."""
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
                return True, seen, None, None                      # gerçek cevap: bekletme bitti
            marked = _block(m)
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
        m = _SYNTHETIC.fullmatch(message)          # biçime uymayan ileti (ör. içerik filtresi) etiketsiz
        raise block_error(*_block(m)) if m else AppError.shared(Shared.CONTENT_BLOCKED)
    if CONTEXT_HINT.search(message):
        raise AppError.shared(Shared.CONTEXT_TOO_LONG)
    raise AppError.shared(Shared.GATEWAY_UNAVAILABLE, "Model akışı yarıda kesildi")


async def _chunks(stream: AsyncIterator[bytes]) -> AsyncIterator[dict[str, Any]]:
    """SSE baytları → JSON parçalar. Akış ortasındaki hata (ör. çıktı koruma kuralı) AppError olur."""
    # İlk içerik işaretse bitişe kadar tutulur (sentetik engel); değilse parçalar aynen akar
    buffer, first = b"", True
    marked: Block | None = None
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
                marked, first = (_block(m) if m else None), False
            if choice.get("finish_reason") and marked is not None:
                raise block_error(*marked)
            if marked is not None:
                held.append(chunk)
                continue
            for h in held:
                yield h
            held.clear()
            yield chunk


def _auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}
