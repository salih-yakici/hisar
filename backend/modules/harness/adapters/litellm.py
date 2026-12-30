"""ModelGateway'in LiteLLM uygulaması (ADR-009). Anahtar doğrulama platform sözleşmesinde (`ApiKeys`, M2).

Bu modülde servis anahtarı alanı YOKTUR: her istek, doğrulanmış müşteri
anahtarıyla yapılır. Master key okunmaz (05-litellm-gateway.md kural 3).

Asistan çalıştırmasının model çağrısı imzalı koruma belirteci taşır (KS, ADR-104; `hisar-guard-token`, Ek 5: `x-`
öneksiz). Öneksiz ad tek başına izden korumaz; loglanan kopyada `infra/litellm/log_redaction.py` gizler (Ek 8).
Profil ve anlamsal denetim çağıranın koruma seçiminden (`CallerKey.guard`), imza kasada (`guard-agent` / `guard-runs`).
"""
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Generator, Mapping
from contextlib import contextmanager
from http import HTTPStatus
from typing import Any, NoReturn
from uuid import UUID

import httpx

from hisar_core.crypto import CryptoError
from hisar_core.errors import AppError, Shared
from hisar_core.gateway_errors import CONTEXT_HINT, block_error, parse_block_message, raise_for_status, send
from hisar_core.headers import GUARD_TOKEN_HEADER
from hisar_core.json_values import as_array, as_object, is_object
from modules.harness.domain.caller import CallerKey

log = logging.getLogger("hisar.agent")
# (kurum, iddialar) → imzalı koruma belirteci (`JobTokens.for_tenant`; süresince önbellekte, bitmeden yenilenir)
GuardTokenFor = Callable[[UUID, Mapping[str, str | bool]], Awaitable[str]]


class LiteLLMUnreachableError(AppError):
    """Model geçidine ulaşılamadı (`gateway_unavailable`): yedek model yalnız kesintide denenir (AHD)."""


class LiteLLMTimeoutError(AppError):
    """Model süresinde cevap vermedi (`model_timeout`); kesinti."""


_OUTAGES: dict[str, type[AppError]] = {Shared.GATEWAY_UNAVAILABLE.value: LiteLLMUnreachableError,
                                       Shared.MODEL_TIMEOUT.value: LiteLLMTimeoutError}


@contextmanager
def _outages() -> Generator[None]:
    """Kesinti hatası kendi türüyle, aynı kod, durum ve ayrıntıyla çıkar; öteki hatalar olduğu gibi. Gövde okunurken
    susan ya da kopan bağlantı da kesintidir (`send` yalnız isteğin açılışını çevirir)."""
    try:
        yield
    except httpx.TimeoutException as exc:
        raise LiteLLMTimeoutError.shared(Shared.MODEL_TIMEOUT) from exc
    except httpx.HTTPError as exc:
        raise LiteLLMUnreachableError.shared(Shared.GATEWAY_UNAVAILABLE) from exc
    except AppError as exc:
        kind = _OUTAGES.get(exc.code)
        if kind is None:
            raise
        raise kind(exc.code, exc.status, exc.message, exc.details) from exc


class LiteLLMGateway:
    outages: tuple[type[AppError], ...] = tuple(_OUTAGES.values())

    def __init__(self, client: httpx.AsyncClient, guard_token: GuardTokenFor | None = None) -> None:
        """`guard_token`: koruma belirteci imzalayıcısı (kasa yoksa None: belirteç gitmez, geçit kurum varsayılanını
        uygular)."""
        self._client, self._guard_token = client, guard_token

    async def complete(self, caller: CallerKey, body: dict[str, Any]) -> dict[str, Any]:
        with _outages():
            r = await send(self._client, await self._chat_request(caller, body))
            _raise_for_status(r)
        data = r.json()
        _raise_if_synthetic_block(data)
        return data

    async def open_stream(self, caller: CallerKey, body: dict[str, Any]) -> AsyncIterator[bytes]:
        with _outages():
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
# İşaret ve akış hata çerçevesi tek ayrıştırıcıyla okunur (`hisar_core.gateway_errors.parse_block_message`; isteğe
# bağlı taraf eki, kelime engelinde etiketsiz `rule=word`, ADR-019): akışsız yolla aynı ayrıntı.
# Kurumun ret metni yalnızca geçidin kendi engel yanıtlarından okunur (ADR-104 Ek 6 madde 4): HTTP 400
# (`raise_for_status`), akış hata çerçevesi (`_raise_stream_error`) ve `content_filter` bitişli akışsız yanıt
# (`_raise_if_synthetic_block`). Akıştaki içerik işareti modelin cevabından ayırt edilemez: orada metin düşer, etiket ve
# taraf kalır (model kurumun metnini taklit edemez). Dış (frontier) model arka ucunda `content_filter` yolu yeniden
# değerlendirilir (ADR-104 §7.13(d)): LiteLLM sağlayıcının güvenlik durmasını da `content_filter`'a eşler.
# Engel: (etiket, taraf); kelime engelinde etiket boş, taraf ek yoksa ya da bilinmiyorsa None
Block = tuple[str, str | None]


def _raise_if_synthetic_block(data: dict[str, Any]) -> None:
    choices = as_array(data.get("choices")) if is_object(data) else []
    if not choices or not is_object(first := choices[0]) or first.get("finish_reason") != "content_filter":
        return
    message = as_object(first.get("message") or first.get("delta"))
    block = parse_block_message(str(message.get("content") or ""))
    raise block_error(*block) if block else block_error("")


def _marker(content: str) -> Block | None:
    """Akıştaki içerik işareti → (etiket, taraf); ekteki kurum metni okunmaz (güvenilmeyen kanal, yukarıdaki kural)."""
    block = parse_block_message(content)
    return block[:2] if block else None


async def _body(r: httpx.Response) -> AsyncIterator[bytes]:
    with _outages():
        async for chunk in r.aiter_raw():
            yield chunk


async def _relay_checked(r: httpx.Response) -> AsyncIterator[bytes]:
    """Sentetik engel akışı (tek içerik olayı "Content blocked: X", ardından bitiş) istemciye yanıt başlamadan
    400'e çevrilir. İçerik taşıyan ilk olay işarete uymuyorsa okunan aynen iletilir;
    gerçek akışta bu yalnızca ilk metin parçasını bekletir."""
    raw = _body(r)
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
            block = None if marked else _marker(content)
            if not block:
                return True, seen, None, None                      # gerçek cevap: bekletme bitti
            marked = block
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
        block = parse_block_message(message)       # biçime uymayan ileti (ör. içerik filtresi) etiketsiz
        raise block_error(*block) if block else AppError.shared(Shared.CONTENT_BLOCKED)
    if CONTEXT_HINT.search(message):
        raise AppError.shared(Shared.CONTEXT_TOO_LONG)
    raise LiteLLMUnreachableError.shared(Shared.GATEWAY_UNAVAILABLE, "Model akışı yarıda kesildi")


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
                marked, first = (_marker(content) if first else None), False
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
