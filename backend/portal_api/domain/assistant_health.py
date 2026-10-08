"""Asistan sağlığı (ADR-031): agent-service'in içeriksiz koşu özetlerinden kurum yöneticisine ölçüler.

Soru/cevap/araç içeriği ve kullanıcı kimliği yok; yalnızca sayılar, süreler, hata kategorisi, koruma kuralı
etiketi, bağlı sistemin (MCP) adı ve istek kimliği (destek referansı). Değerlendirme koşuları (kanal "eval")
ölçülere girmez.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

RECENT_ERRORS = 20
BUILTIN_NAMES = {"dokuman-asistani": "Doküman asistanı"}


@dataclass(frozen=True)
class AssistantHealth:
    slug: str
    name: str
    runs: int
    answered: int
    not_found: int
    errors: int
    avg_ms: int
    p95_ms: int
    avg_context_tokens: int = 0       # ortalama bağlam (token): KV cache baskısı (ADR-032)
    windowed: int = 0                 # geçmişi bütçeye sığmayıp kırpılan koşu
    errors_by_category: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class GuardBlocks:
    rule: str                 # TCKN, IBAN… ya da "word" (kelime listesi; kelime asla)
    count: int


@dataclass(frozen=True)
class ConnectionHealth:
    connection: str           # bağlı sistemin görünen adı (mcp:<ad>/<araç>)
    calls: int
    failed: int
    failures_by_reason: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class RecentError:
    started_at: datetime
    assistant_slug: str
    assistant_name: str
    error_code: str
    error_category: str
    guard_rule: str | None
    request_id: str | None


@dataclass(frozen=True)
class HealthReport:
    start: date
    end: date
    assistants: list[AssistantHealth]
    guard_blocks: list[GuardBlocks]
    connections: list[ConnectionHealth]
    recent_errors: list[RecentError]
    retention_days: int


def name_of(slug: str, names: dict[str, str]) -> str:
    return names.get(slug) or BUILTIN_NAMES.get(slug) or slug
