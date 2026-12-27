"""Webhook (ADR-048): olaylar, içeriksiz gövde, imza ve yeniden deneme takvimi — saf.

Gövdede içerik yok (ANAYASA §7.7): çalıştırma kimliği, durum, model, olay, bekleyen aracın adı. Müşteri ayrıntıyı
`GET /v1/runs/{id}` ile anahtarıyla alır. İmza Stripe kalıbı: `t=<unix>,v1=<hex HMAC-SHA256(t + "." + gövde)>`.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from typing import Any

from modules.voice.contract import CallOutcomeRecorded

_STATUS_EVENT = {"requires_action": "run.requires_action", "completed": "run.completed", "failed": "run.failed"}
SUSPEND_AFTER = 5            # art arda başarısız teslim (son denemesi de düşen) → adres askıya alınır


def event_for(status: str) -> str | None:
    return _STATUS_EVENT.get(status)


def payload(run: dict[str, Any], event: str) -> dict[str, Any]:
    required: dict[str, Any] = run.get("required_action") or {}
    action: dict[str, Any] = required.get("action") or {}
    error: dict[str, Any] = run.get("error") or {}
    return {"id": f"evt_{uuid.uuid4().hex}", "type": event, "created": int(time.time()),
            "data": {"run_id": run["id"], "status": run["status"], "model": run["model"],
                     **({"tool": action.get("tool")} if action.get("tool") else {}),
                     **({"error": error.get("code")} if error else {})}}


def call_outcome_source(call_id: str) -> str:
    """Görüşme sonucu teslimlerinin kaynak anahtarı (göç 0113 tekil dizini): iç olay adı (voice sözleşmesi) + görüşme;
    görüşme başına bir teslim. Dış olay adı (`voice.call.outcome_recorded`) ayrıdır: webhook listesi ve gövde."""
    return f"{CallOutcomeRecorded.NAME}:{call_id}"


def run_source(run: dict[str, Any]) -> str:
    """Koşu olayının kaynak anahtarı: koşu, durum ve onayda bekleyen işlem. Kurtarılan iş aynı bildirimi ikinci kez
    açmaz; aynı koşunun sonraki onayı yeni bir olaydır (CY2)."""
    required: dict[str, Any] = run.get("required_action") or {}
    action: dict[str, Any] = required.get("action") or {}
    return f"run:{run['id']}:{run['status']}:{action.get('id') or ''}"


def source_payload(event: str, source_key: str, data: dict[str, Any]) -> dict[str, Any]:
    """Olay kaynaklı teslimin gövdesi (ADR-100, ADR-048 eki): içeriksiz, kimliği kaynaktan türetilir — aynı olay her
    yeniden denemede aynı `id` (müşterinin `Idempotency-Key`'i) taşır."""
    return {"id": f"evt_{uuid.uuid5(uuid.NAMESPACE_URL, f'hisar:{event}:{source_key}').hex}", "type": event,
            "created": int(time.time()), "data": data}


def body(data: dict[str, Any]) -> bytes:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()


def sign(secret: str, raw: bytes, now: int | None = None) -> str:
    ts = str(now if now is not None else int(time.time()))
    digest = hmac.new(secret.encode(), ts.encode() + b"." + raw, hashlib.sha256).hexdigest()
    return f"t={ts},v1={digest}"


def verify(secret: str, raw: bytes, header: str, tolerance_s: int = 300, now: int | None = None) -> bool:
    """Müşterinin yapacağı denetim (belgedeki örnekle aynı); testlerde imzanın doğrulanabilirliği için."""
    try:
        parts = dict(p.split("=", 1) for p in header.split(","))
        ts = int(parts["t"])
    except (ValueError, KeyError):
        return False
    if abs((now if now is not None else int(time.time())) - ts) > tolerance_s:
        return False
    expected = hmac.new(secret.encode(), str(ts).encode() + b"." + raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, parts.get("v1", ""))


def backoff_s(attempt: int) -> int:
    """1. denemeden sonra 30 sn, ×4 büyür: 30 sn, 2 dk, 8 dk, 32 dk, ~2 sa, ~8.5 sa (6 denemede ~11 sa)."""
    return min(30 * 4 ** max(0, attempt - 1), 12 * 3600)
