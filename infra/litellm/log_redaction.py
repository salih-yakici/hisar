"""Koruma belirtecini loglanan kopyadan çıkaran geçit kancası (GTI, ADR-104; docs/05 › Koruma belirteci ve izler).

LiteLLM gelen başlıkları üst veriye yazar ve `langfuse_otel` o üst veriyi ize taşır; başlık süzgeci yalnızca kimlik
başlıklarını tanır. `logging_hook` / `async_logging_hook` LiteLLM'in loglanan kopyayı maskelemek için belgelediği
noktadır ve yalnızca başarılı istekte çağrılır (hatalı isteğin izi Langfuse'a gitmez: `failure_callback: []`).

Gizleme ada göredir, yol listesine bağlı değildir. İsteğin canlı sözlükleri değişmez, yalnızca değişen dal kopyalanır:
geçit belirteci cevap denetiminde aynı sözlüklerden okur ve gövdede base64 resim olabilir. Kanca hata yükseltmez ve
gizlenmemiş kayıt döndürmez; yükseltseydi LiteLLM gizlenmemiş kaydı ize yazardı. Üç kademe: gizleme, belirteç
taşıyan alanları atma, boş üst veri.
"""
import logging
from typing import Any

from litellm.integrations.custom_logger import CustomLogger

# Ad LiteLLM'in ağacında: sır maskesi ve JSON biçimi onun handler'ında; `hisar.*` kayıtları maskesiz düz metin çıkar
log = logging.getLogger("LiteLLM.hisar")

# `hisar_core.headers` ile aynı (backend/tests/test_litellm_log_redaction.py eşitler); bu dosya LiteLLM konteynerinde
# koşar, `hisar_core` orada yok. Eski ad `x-hisar-guard-token` kalkınca buradan da kalkar.
GUARD_TOKEN_HEADERS = frozenset({"hisar-guard-token", "x-hisar-guard-token"})
REDACTED = "***"

PARAMS, PAYLOAD = "litellm_params", "standard_logging_object"
REQUEST_BRANCHES = ("metadata", "litellm_metadata", "proxy_server_request")


def _is_token_header(key: Any) -> bool:
    return isinstance(key, str) and key.lower() in GUARD_TOKEN_HEADERS


def redact(node: Any) -> Any:
    """Belirteç başlıklarının değeri gizlenmiş kopya; değişiklik yoksa nesnenin kendisi."""
    if isinstance(node, dict):
        clean = {key: REDACTED if _is_token_header(key) else redact(value) for key, value in node.items()}
        return clean if any(clean[key] is not node[key] for key in clean) else node
    if isinstance(node, list | tuple):
        items = [redact(item) for item in node]
        if all(new is old for new, old in zip(items, node, strict=True)):
            return node
        return items if isinstance(node, list) else tuple(items)
    return node


def redact_record(kwargs: dict) -> dict:
    """Birinci kademe: istek üst verisi ve hazır yük, belirteç gizlenmiş."""
    params = kwargs.get(PARAMS) or {}
    branches = {name: redact(params[name]) for name in REQUEST_BRANCHES if name in params}
    return {**kwargs, PARAMS: {**params, **branches}, PAYLOAD: redact(kwargs.get(PAYLOAD))}


def _is_clean(node: Any) -> bool:
    """Belirteç adı hiçbir derinlikte yok. Özyinelemesiz, döngüde biter; içi okunamayan nesne temiz sayılmaz."""
    seen, pending = set(), [node]
    while pending:
        item = pending.pop()
        if item is None or isinstance(item, str | int | float) or id(item) in seen:
            continue
        if type(item) not in (dict, list, tuple):
            return False
        seen.add(id(item))
        if isinstance(item, dict) and any(_is_token_header(key) for key in item):
            return False
        pending.extend(item.values() if isinstance(item, dict) else item)
    return True


def _clean_fields(node: Any) -> dict:
    if not isinstance(node, dict):
        return {}
    return {key: value for key, value in node.items() if not _is_token_header(key) and _is_clean(value)}


def drop_unclean_fields(kwargs: dict) -> dict:
    """İkinci kademe: belirteç taşıyan ya da okunamayan alan bütünüyle atılır, kalan alan aynı nesnedir. Bütçe
    rezervasyonu ve yükün zorunlu alanları kalmalıdır: yoksa harcama yazılmaz, bütçeli anahtar 429 alır (ölçüldü)."""
    params, payload = kwargs.get(PARAMS) or {}, kwargs.get(PAYLOAD)
    branches = {name: _clean_fields(params[name]) for name in REQUEST_BRANCHES if name in params}
    if payload is not None:                           # yük kurulamadıysa LiteLLM harcamayı yüksüz yazar
        payload = {**_clean_fields(payload), "metadata": _clean_fields(payload.get("metadata"))}
    return {**kwargs, PARAMS: {**params, **branches}, PAYLOAD: payload}


def empty_record(kwargs: dict) -> dict:
    """Son çare: istek üst verisi boş, hazır yük yok. Belirteç kalmaz; iz ve harcama satırı kaybolur,
    bütçeli anahtar birkaç istek sonra 429 alır (ölçüldü)."""
    record = {**kwargs, PARAMS: {name: {} for name in REQUEST_BRANCHES}}
    record.pop(PAYLOAD, None)
    return record


class GuardTokenRedactor(CustomLogger):
    """LiteLLM günlük kancası: kaydı değiştirir, isteği ve cevabı değiştirmez."""

    def logging_hook(self, kwargs: dict, result: Any, call_type: str) -> tuple[dict, Any]:
        try:
            return redact_record(kwargs), result
        except Exception:
            log.error("guard_token.redact_failed", exc_info=True)
        try:
            return drop_unclean_fields(kwargs), result
        except Exception:
            log.error("guard_token.drop_failed", exc_info=True)
        return empty_record(kwargs), result

    async def async_logging_hook(self, kwargs: dict, result: Any, call_type: str) -> tuple[dict, Any]:
        return self.logging_hook(kwargs, result, call_type)


guard_token_redactor = GuardTokenRedactor()
