"""Kurumun webhook ayarı (ADR-048): adres, olaylar, imza sırrı — saf kurallar.

Adres tek SSRF denetiminden (`hisar_core.urls.clean_url`, DZ4 adım 3) webhook politikasıyla geçer: https ve genel ad,
sorgu serbest, port serbest, en çok 500 karakter; kullanıcı bilgisi, parça yok. Geliştirme ana makinesi
(MCP_DEV_HOSTS, ör. mcp-demo) düz http olabilir. Asıl SSRF koruması çıkış vekilinde; burası erken uyarı.
"""
from __future__ import annotations

import secrets
from collections.abc import Mapping
from types import MappingProxyType

from hisar_core.errors import AppError
from hisar_core.urls import UrlPolicy

CALL_OUTCOME_EVENT = "voice.call.outcome_recorded"     # görüşme sonucu kaydedildi (ADR-100; kaynak voice olayı)
EVENTS = ("run.requires_action", "run.completed", "run.failed", CALL_OUTCOME_EVENT)
URL_POLICY = UrlPolicy(allow_query=True, ports=None, max_length=500)


# Deneme teslimi (K9, GS): olay başına sahte gövde verisi — içeriksiz, `test: true`. Her olayın satırı olmalı
# (birim testi `set(TEST_DATA) == set(EVENTS)`); salt okunur
TEST_DATA: Mapping[str, Mapping[str, object]] = MappingProxyType({
    "run.requires_action": {"run_id": "test", "status": "requires_action", "model": "assistant:deneme",
                            "tool": "deneme_araci", "test": True},
    "run.completed": {"run_id": "test", "status": "completed", "model": "assistant:deneme", "test": True},
    "run.failed": {"run_id": "test", "status": "failed", "model": "assistant:deneme", "error": "deneme", "test": True},
    CALL_OUTCOME_EVENT: {"call_id": "test", "test": True},
})


def trial_event(events: tuple[str, ...]) -> str:
    """Denemenin olayı: adresin abone olduğu ilk olay (kayıtlı sırayla). Olay listesi `clean_events` ve CHECK ile en az
    bir bilinen olay; eşleşme yoksa hata (abone olmadığı olay sessizce gönderilmez)."""
    event = next((e for e in events if e in TEST_DATA), None)
    if event is None:
        raise ValueError(f"deneme olayı yok: adresin olayları bilinmiyor ({', '.join(events)[:120]})")
    return event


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
