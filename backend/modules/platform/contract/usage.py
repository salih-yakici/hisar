"""Kurum kullanım raporu (ADR-018): LiteLLM günlük kullanımından, kurumun takımına süzülmüş."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from enum import StrEnum

from hisar_core.errors import AppError

MAX_RANGE_DAYS = 400
PORTAL_CHAT_LABEL = "Portal sohbeti"
EMBED_LABEL = "Gömülü asistanlar"
GUARD_JUDGE_LABEL = "Koruma"            # kurumun yargıç anahtarları (KS K1; takma ad "<kısa ad>/koruma-<ek>")


@dataclass(frozen=True)
class Metrics:
    requests: int = 0
    failed: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    spend: float = 0.0

    @property
    def tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def priced(self, factor: float) -> Metrics:
        """Liste fiyatı → kurum fiyatı (ADR-030); token ve istek sayıları değişmez."""
        return replace(self, spend=round(self.spend * factor, 6))

    def __add__(self, other: Metrics) -> Metrics:
        return Metrics(self.requests + other.requests, self.failed + other.failed,
                       self.prompt_tokens + other.prompt_tokens, self.completion_tokens + other.completion_tokens,
                       round(self.spend + other.spend, 6))


@dataclass(frozen=True)
class DayUsage:
    day: date
    metrics: Metrics
    # LiteLLM model grubu (hisar-…) — iç ad DEĞİL
    by_model: dict[str, Metrics] = field(default_factory=dict[str, Metrics])
    # anahtar özeti → (takma ad, ölçü)
    by_key: dict[str, tuple[str, Metrics]] = field(default_factory=dict[str, tuple[str, Metrics]])


class UsageKind(StrEnum):
    """Kullanım satırının türü: anahtar satırlarında müşteri anahtarı | portal sohbeti | gömme; model ve asistan
    satırlarında boş."""
    NONE = ""
    CUSTOMER = "customer"
    PORTAL = "portal"
    EMBED = "embed"


@dataclass(frozen=True)
class NamedUsage:
    name: str
    metrics: Metrics
    kind: UsageKind = UsageKind.NONE
    ref: str | None = None  # asistanlarda slug (Analitik'te asistan görünümüne geçiş)


@dataclass(frozen=True)
class UsageReport:
    start: date
    end: date
    totals: Metrics
    previous: Metrics
    daily: list[DayUsage]
    by_model: list[NamedUsage]
    by_key: list[NamedUsage]
    by_assistant: list[NamedUsage]
    monthly_budget: float | None = None     # kurum fiyatıyla; None = sınırsız (ADR-030)
    month_spend: float = 0.0                # bu takvim ayı, kurum fiyatıyla (bütçenin dönemi)
    # gün → anahtar adı → istek
    key_days: dict[date, dict[str, int]] = field(default_factory=dict[date, dict[str, int]])


def price_days(days: list[DayUsage], factor: float) -> list[DayUsage]:
    """Günlük kullanımı kurum fiyatına çevirir (LiteLLM liste fiyatıyla tutar)."""
    if factor == 1:
        return days
    return [replace(d, metrics=d.metrics.priced(factor),
                    by_model={k: m.priced(factor) for k, m in d.by_model.items()},
                    by_key={k: (n, m.priced(factor)) for k, (n, m) in d.by_key.items()}) for d in days]


def clean_range(start: date | None, end: date | None, today: date) -> tuple[date, date]:
    end = end or today
    start = start or end - timedelta(days=29)
    if start > end:
        raise AppError("validation_error", 422, "Başlangıç bitişten sonra olamaz")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise AppError("validation_error", 422, f"En fazla {MAX_RANGE_DAYS} günlük aralık")
    return start, end


def previous_range(start: date, end: date) -> tuple[date, date]:
    length = (end - start).days + 1
    return start - timedelta(days=length), start - timedelta(days=1)


def fill_days(days: list[DayUsage], start: date, end: date) -> list[DayUsage]:
    """Kullanımsız günler de sıfırla görünür (grafik ve ısı haritası boşluksuz)."""
    by_day = {d.day: d for d in days}
    out: list[DayUsage] = []
    cur = start
    while cur <= end:
        out.append(by_day.get(cur, DayUsage(cur, Metrics())))
        cur += timedelta(days=1)
    return out


def total(days: list[DayUsage]) -> Metrics:
    acc = Metrics()
    for d in days:
        acc = acc + d.metrics
    return acc


OTHER_MODEL = ""     # model grubu olmayan çağrılar (MCP aracı, başarısız istek) ve artık olmayan adlar


def model_labeler(current: set[str], roles: dict[str, str],
                  legacy: dict[str, str] | None = None) -> Callable[[str], str]:
    """LiteLLM geçmişindeki ad → bugün portalde gösterilen ad. ADR-026 öncesi kayıtlar rol adını taşır
    (strong, judge…), önek değişikliğinden önceki kayıtlar eski öneki (bp-…): ikisi de güncel ada (hisar-…)
    birleşir. Tanınmayan ve boş adlar tek "diğer" satırında."""
    legacy = legacy or {}

    def label(name: str) -> str:
        if name in current:
            return name
        return roles.get(name) or legacy.get(name, OTHER_MODEL)
    return label


def relabel_models(days: list[DayUsage], label: Callable[[str], str]) -> list[DayUsage]:
    out: list[DayUsage] = []
    for d in days:
        acc: dict[str, Metrics] = {}
        for name, m in d.by_model.items():
            key = label(name)
            acc[key] = acc.get(key, Metrics()) + m
        out.append(replace(d, by_model=acc))
    return out


def by_model(days: list[DayUsage]) -> list[NamedUsage]:
    acc: dict[str, Metrics] = {}
    for d in days:
        for name, m in d.by_model.items():
            acc[name] = acc.get(name, Metrics()) + m
    return sorted((NamedUsage(n, m) for n, m in acc.items()), key=lambda u: -u.metrics.requests)


def chat_token_price(days: list[DayUsage]) -> float:
    """Dönemin sohbet modellerinde token başına ortalama harcama (KK kişi başına yaklaşık harcama). Gömme modeli
    (tamamlama tokenı yok) ucuz ve çok tokenlı olduğu için ortalamaya girmez."""
    tokens = spend = 0.0
    for d in days:
        for m in d.by_model.values():
            if m.completion_tokens:
                tokens += m.tokens
                spend += m.spend
    return spend / tokens if tokens else 0.0


def key_identity(key_hash: str, alias: str, names: dict[str, str], portal_keys: set[str],
                 embed_keys: frozenset[str] = frozenset()) -> tuple[str, UsageKind]:
    """(gösterilen ad, tür). Portal sohbet, gömme ve koruma (yargıç) anahtarları birer satırda toplanır. Silinmiş
    anahtarın adı
    listede yoksa LiteLLM'deki takma ad "<kısa ad>/<ad>" biçiminden alınır."""
    if key_hash in portal_keys or "/portal-sohbet-" in alias:
        return PORTAL_CHAT_LABEL, UsageKind.PORTAL
    if key_hash in embed_keys or "/gomme-" in alias:
        return EMBED_LABEL, UsageKind.EMBED
    if "/koruma-" in alias:
        return GUARD_JUDGE_LABEL, UsageKind.CUSTOMER
    short = alias.split("/", 1)[1] if "/" in alias else alias
    return names.get(key_hash) or short or "Silinmiş anahtar", UsageKind.CUSTOMER


def by_key(days: list[DayUsage], names: dict[str, str], portal_keys: set[str],
           embed_keys: frozenset[str] = frozenset()) -> list[NamedUsage]:
    acc: dict[tuple[str, UsageKind], Metrics] = {}
    for d in days:
        for key_hash, (alias, m) in d.by_key.items():
            ident = key_identity(key_hash, alias, names, portal_keys, embed_keys)
            acc[ident] = acc.get(ident, Metrics()) + m
    return sorted((NamedUsage(n, m, k) for (n, k), m in acc.items()), key=lambda u: -u.metrics.requests)


def key_days(days: list[DayUsage], names: dict[str, str], portal_keys: set[str],
             embed_keys: frozenset[str] = frozenset()) -> dict[date, dict[str, int]]:
    """Gün → anahtar adı → istek (Analitik'te seçilen anahtarın günlük serisi)."""
    out: dict[date, dict[str, int]] = {}
    for d in days:
        row = out.setdefault(d.day, {})
        for key_hash, (alias, m) in d.by_key.items():
            name = key_identity(key_hash, alias, names, portal_keys, embed_keys)[0]
            row[name] = row.get(name, 0) + m.requests
    return out


def with_spend_rounded(m: Metrics) -> Metrics:
    return replace(m, spend=round(m.spend, 4))
