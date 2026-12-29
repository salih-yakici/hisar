"""Asistan sağlığı (ADR-031): agent-service'in içeriksiz koşu özetlerinden kurum yöneticisine ölçüler.

Soru/cevap/araç içeriği ve kullanıcı kimliği yok; yalnızca sayılar, süreler, hata kategorisi, koruma kuralı
etiketi, bağlı sistemin (MCP) adı ve istek kimliği (destek referansı). Değerlendirme koşuları (kanal "eval")
ölçülere girmez.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any
from uuid import UUID

from modules.studio.contract import GENERAL_NAME, GENERAL_SLUG, Assistant, GeneralAssistantSettings

RECENT_ERRORS = 20
BUILTIN_NAMES = {"document-assistant": "Doküman asistanı", GENERAL_SLUG: GENERAL_NAME}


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
    errors_by_category: dict[str, int] = field(default_factory=dict[str, int])
    liked: int = 0                    # 👍 / 👎 sayısı (ADR-036/038); içerik yok
    disliked: int = 0


@dataclass(frozen=True)
class GuardBlocks:
    rule: str                 # TCKN, IBAN… ya da "word" (kelime listesi; kelime asla)
    count: int


@dataclass(frozen=True)
class Reliability:
    reason: str               # empty, invalid_args, fabricated_file, fabricated_approval, announced_action…
    count: int                # ajan katmanının bu nedenle yeniden denediği model turu


@dataclass(frozen=True)
class ConnectionHealth:
    connection: str           # bağlı sistemin görünen adı (mcp:<ad>/<araç>)
    calls: int
    failed: int
    failures_by_reason: dict[str, int] = field(default_factory=dict[str, int])


@dataclass(frozen=True)
class RecentError:
    started_at: datetime
    assistant_slug: str
    assistant_name: str
    error_code: str
    error_category: str
    guard_rule: str | None
    request_id: str | None
    run_id: UUID | None = None        # koşu izi ekranı (ADR-050)


@dataclass(frozen=True)
class HealthReport:
    start: date
    end: date
    assistants: list[AssistantHealth]
    guard_blocks: list[GuardBlocks]
    connections: list[ConnectionHealth]
    recent_errors: list[RecentError]
    retention_days: int
    daily: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])   # asistan × gün (ısı haritası)
    pending_candidates: int = 0                          # kurumda bekleyen değerlendirme adayı (Panel özeti)
    reliability: list[Reliability] = field(default_factory=list[Reliability])   # DG: yakalanıp yeniden denenen sorunlar


def assistant_names(assistants: Iterable[Assistant], general: GeneralAssistantSettings | None) -> dict[str, str]:
    """slug → görünen ad: yerleşikler (genel asistanda kurumun verdiği ad, IKK) ve kurumun asistanları. `general` yoksa
    (operatör ekranı) genel asistanın adı sabittir."""
    named = {GENERAL_SLUG: general.name} if general and general.name else {}
    return {**BUILTIN_NAMES, **named, **{a.slug: a.name for a in assistants}}


def name_of(slug: str, names: dict[str, str]) -> str:
    return names.get(slug) or BUILTIN_NAMES.get(slug) or slug


# --- operatör: kurumlar arası (ADR-032) -------------------------------------------------------------------

@dataclass(frozen=True)
class HealthThresholds:
    min_runs: int = 20
    error_rate: float = 0.05
    p95_ms: int = 30_000
    not_found_rate: float = 0.40


@dataclass(frozen=True)
class OpsAssistantHealth:
    tenant_slug: str
    tenant_name: str
    assistant_slug: str
    assistant_name: str
    runs: int
    not_found: int
    errors: int
    our_errors: int                   # bizim tarafımızdaki hata: model, zaman aşımı, iç, arama
    avg_ms: int
    p95_ms: int
    avg_context_tokens: int
    flags: tuple[str, ...]            # errors | slow | not_found
    liked: int = 0                    # 👍 / 👎 sayısı (ADR-036); içerik yok
    disliked: int = 0


def flags_of(runs: int, our_errors: int, not_found: int, p95_ms: int, t: HealthThresholds) -> tuple[str, ...]:
    """Az koşuda oran gürültüdür: min_runs altında işaret yok. Sıra önem sırası (sıralamada kullanılır)."""
    if runs < t.min_runs:
        return ()
    flags: list[str] = []
    if our_errors / runs > t.error_rate:
        flags.append("errors")
    if p95_ms > t.p95_ms:
        flags.append("slow")
    if not_found / runs > t.not_found_rate:
        flags.append("not_found")
    return tuple(flags)


_SEVERITY = {"errors": 3, "slow": 2, "not_found": 1}


def ops_sort_key(row: OpsAssistantHealth) -> tuple[int, int]:
    return (-sum(_SEVERITY[f] for f in row.flags), -row.runs)
