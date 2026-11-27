"""Kurumun webhook ayarı (ADR-048): adres, olaylar, imza sırrı — saf kurallar.

Adres tek SSRF denetiminden (`hisar_core.urls.clean_url`, DZ4 adım 3) webhook politikasıyla geçer: https ve genel ad,
sorgu serbest, port serbest, en çok 500 karakter; kullanıcı bilgisi, parça yok. Geliştirme ana makinesi
(MCP_DEV_HOSTS, ör. mcp-demo) düz http olabilir. Asıl SSRF koruması çıkış vekilinde; burası erken uyarı.
"""
from __future__ import annotations

import secrets

from hisar_core.errors import AppError
from hisar_core.urls import UrlPolicy

CALL_OUTCOME_EVENT = "voice.call.outcome_recorded"     # görüşme sonucu kaydedildi (ADR-100; kaynak voice olayı)
EVENTS = ("run.requires_action", "run.completed", "run.failed", CALL_OUTCOME_EVENT)
URL_POLICY = UrlPolicy(allow_query=True, ports=None, max_length=500)


def secret_context(webhook_id: object) -> str:
    """İmza sırrının şifreleme bağlamı (SG F1.7): başka webhook'a taşınamaz."""
    return f"webhook:{webhook_id}"


def clean_events(raw: list[str]) -> tuple[str, ...]:
    events = tuple(dict.fromkeys(e for e in raw if e in EVENTS))
    if not events or len(events) != len(set(raw)):
        raise AppError("validation_error", 422, f"Olaylar: {', '.join(EVENTS)}")
    return events


def new_secret() -> str:
    return "whsec_" + secrets.token_urlsafe(32)
