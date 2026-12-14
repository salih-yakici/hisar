"""Model geçidi (LiteLLM) yanıtının hata eşlemesi: tek tablo (DZ4 adım 2, ADR-095).

Eşleme harness, inference, connections ve platform'da kullanılır; model geçidi bir porttur (B5), eşleme altyapıdır
(B6). Sıra: 200 geçer → 401 / 403 `denied` → 429 bütçe ya da hız sınırı → 408 / 504 zaman aşımı → bağlam aşımı ipucu
→ 5xx ulaşılamadı → koruma kuralı engeli → 400 içinde bütçe → kalan 4xx `gateway_rejected` 400. Ham LiteLLM mesajı
müşteriye aktarılmaz: takım, bütçe, iç model adı sızabilir (security Ö9)."""
from __future__ import annotations

import re
from http import HTTPStatus

import httpx

from hisar_core.errors import AppError, Shared
from hisar_core.json_values import as_object, is_object

# Bağlam aşımı: LiteLLM ContextWindowExceededError, vLLM "maximum context length" (ham metin aktarılmaz)
CONTEXT_HINT = re.compile(r"contextwindowexceeded|context length|context_length_exceeded|context window", re.I)
GUARD_LABEL = re.compile(r"[A-Za-z0-9_]{1,24}")
# Koruma Servisi'nin engel iletisi (KS, Generic Guardrail API `blocked_reason`): "Content blocked: <ETİKET>", isteğe
# bağlı taraf ekiyle "Content blocked: <ETİKET> (input|output)" (KSD); eksiz eski biçim de geçerli (taraf yok).
# Ekin içi bilinmiyorsa yalnızca ek düşer, etiket kalır. Kurumun ret metni varsa sonda ": <metin>" (tek satır, en çok
# 500; KYR); ekten sonra başka biçimde serbest metin varsa ileti biçime uymaz.
_MESSAGE_LABEL = re.compile(r"Content blocked: ([A-Za-z0-9_]{1,24})(?: \(([^()]*)\))?(?:: (.{1,500}))?")
_SIDES = frozenset({"input", "output"})
_WORD = "word"                  # kelime engelinin etiketi: gizli kelime yerine (ADR-019)
_BLOCKED = "Content blocked"
_TIMEOUTS = (HTTPStatus.REQUEST_TIMEOUT, HTTPStatus.GATEWAY_TIMEOUT)
_DENIED = (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN)


async def send(client: httpx.AsyncClient, request: httpx.Request, *, stream: bool = False) -> httpx.Response:
    """Geçide istek: zaman aşımı `model_timeout` 504, ulaşılamazsa `gateway_unavailable` 502."""
    try:
        return await client.send(request, stream=stream)
    except httpx.TimeoutException as exc:
        raise AppError.shared(Shared.MODEL_TIMEOUT) from exc
    except httpx.HTTPError as exc:
        raise AppError.shared(Shared.GATEWAY_UNAVAILABLE) from exc


def raise_for_status(r: httpx.Response, *, denied: Shared) -> None:
    """Geçidin yanıtı → AppError (tablo modül belgesinde). `denied`: anahtarın modele izni yok (401 / 403)."""
    status = r.status_code
    if status == HTTPStatus.OK:
        return
    if status in _DENIED:
        raise AppError.shared(denied)
    if status == HTTPStatus.TOO_MANY_REQUESTS:
        raise AppError.shared(Shared.BUDGET_EXCEEDED if is_budget(r) else Shared.QUOTA_EXCEEDED)
    if status in _TIMEOUTS:
        raise AppError.shared(Shared.MODEL_TIMEOUT)
    if CONTEXT_HINT.search(_error_text(r)):
        raise AppError.shared(Shared.CONTEXT_TOO_LONG)
    if r.is_server_error:
        raise AppError.shared(Shared.GATEWAY_UNAVAILABLE)
    block = guardrail_block(r)
    if block is not None:
        raise block_error(*block)
    if is_budget(r):            # LiteLLM bütçe aşımını 400 ile de döndürebiliyor
        raise AppError.shared(Shared.BUDGET_EXCEEDED)
    raise AppError.shared(Shared.GATEWAY_REJECTED)


def is_budget(r: httpx.Response) -> bool:
    """Takım / anahtar bütçesi (ADR-030): ham mesaj takım kimliği taşır, aktarılmaz."""
    error = _error(r)
    return error.get("type") == "budget_exceeded" or "budget has been exceeded" in str(error.get("message", "")).lower()


def guardrail_block(r: httpx.Response) -> tuple[str, str | None, str | None] | None:
    """Koruma kuralı engeli (ADR-019): 400 "Content blocked" → (etiket, taraf, kurum metni). Etiket (TCKN, IBAN,
    GUARD_<KATEGORİ>…) LiteLLM içerik filtresinde `provider_specific_fields.pattern`'den; yoksa iletiden (Koruma
    Servisi: "Content blocked: <ETİKET>", KS). Kelime engelinde ve etiketsiz iletide boş — kurumun gizli kelimesi
    yanıta yazılmaz (içerik filtresinin "Content blocked: keyword '…' detected" iletisi etiket biçimine uymaz).
    Taraf (`input` / `output`) ve kurumun ret metni yalnızca Koruma Servisi iletisinden (KSD, KYR); ek yoksa ya da
    içi bilinmiyorsa taraf yok (etiket kalır)."""
    if r.status_code != HTTPStatus.BAD_REQUEST:
        return None
    error = _error(r)
    message = str(error.get("message", ""))
    if not message.startswith(_BLOCKED):
        return None
    fields = error.get("provider_specific_fields")
    pattern = str(fields.get("pattern") or "") if is_object(fields) else ""
    if pattern:
        return (pattern.upper() if GUARD_LABEL.fullmatch(pattern) else "", None, None)
    return parse_block_message(message) or ("", None, None)


def parse_block_message(text: str) -> tuple[str, str | None, str | None] | None:
    """Koruma Servisi engel iletisi → (etiket, taraf, kurum metni); tek ayrıştırıcı (harness akış ve sentetik engel
    de bunu kullanır). Tam eşleşme: "Content blocked: <ETİKET>", isteğe bağlı " (input|output)" eki ve isteğe bağlı
    ": <metin>" (kurumun ret metni, en çok 500; KYR); uymazsa `None`. Kelime engelinde etiket boş dize (gizli kelime
    yazılmaz, ADR-019). Taraf yalnızca `input` / `output`; ekin içi bilinmiyorsa taraf `None`, etiket korunur."""
    m = _MESSAGE_LABEL.fullmatch(text)
    if m is None:
        return None
    side = m.group(2) if m.group(2) in _SIDES else None
    return (m.group(1) if m.group(1) != _WORD else "", side, m.group(3))


def block_error(label: str, side: str | None = None, refusal: str | None = None) -> AppError:
    """Kural etiketi (TCKN, IBAN…) `details` ile; kelime listesi engelinde etiket "word" — kurumun gizli kelimesi
    asla yazılmaz (ADR-019). Taraf (`input`: kullanıcının iletisi, `output`: asistanın cevabı) biliniyorsa ayrıca
    `side` ayrıntısı (KSD). Kurumun ret metni (`refusal`) varsa ileti odur ve `{field: "message", issue: "tenant"}`
    işareti eklenir (KYR; metin `details`'e yazılmaz); yoksa ileti bugünkü sabit metin."""
    suffix = f" ({label})" if label else ""
    details = [{"field": "rule", "issue": label or _WORD}]
    if side:
        details.append({"field": "side", "issue": side})
    if refusal:
        details.append({"field": "message", "issue": "tenant"})
    message = refusal or f"İleti kurumun koruma kuralına takıldı{suffix}"
    return AppError.shared(Shared.CONTENT_BLOCKED, message, details)


def _error(r: httpx.Response) -> dict[str, object]:
    try:
        body: object = r.json()
    except ValueError:
        return {}
    return as_object(body.get("error")) if is_object(body) else {}


def _error_text(r: httpx.Response) -> str:
    error = _error(r)
    return f"{error.get('type', '')} {error.get('message', '')}" if error else ""
