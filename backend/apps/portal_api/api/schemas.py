from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, Self
from uuid import UUID

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

from modules.platform.contract import UsageKind


class OutModel(BaseModel):
    """Çıkış şemalarının tabanı (kod standardı 4): görünümden `Model.model_validate(view)`; aynı adlı alanlar
    pydantic `from_attributes` ile okunur. Yalnızca adı ya da biçimi değişen alan açık yazılır:
    `Model.of(view, alan=...)`."""
    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def of(cls, view: object, /, **changed: object) -> Self:
        return cls.model_validate(_Changed(view, changed))


class _Changed:
    """`from_attributes` okumasında açık yazılan alanlar görünümün önüne geçer."""
    __slots__ = ("_changed", "_view")

    def __init__(self, view: object, changed: Mapping[str, object]) -> None:
        self._view, self._changed = view, changed

    def __getattr__(self, name: str) -> object:
        return self._changed[name] if name in self._changed else getattr(self._view, name)


@dataclass(frozen=True, slots=True)
class Page:
    limit: int
    offset: int = 0


def page(max_limit: int = 100) -> Callable[..., Page]:
    """Sayfalama bağımlılığı (yalnızca `limit`); üst sınır uç başına."""
    def dependency(limit: int = Query(50, ge=1, le=max_limit)) -> Page:
        return Page(limit)
    return dependency


def offset_page(max_limit: int = 100) -> Callable[..., Page]:
    """`limit` + `offset` alan uçlar için sayfalama bağımlılığı."""
    def dependency(limit: int = Query(50, ge=1, le=max_limit), offset: int = Query(0, ge=0, le=100_000)) -> Page:
        return Page(limit, offset)
    return dependency


class EvalScoreOut(OutModel):
    run_id: UUID
    finished_at: datetime | None
    total: int
    passed: int
    partial: int
    failed: int
    score: float                      # geçen / toplam


class QuestionTopicOut(OutModel):
    label: str                        # konunun temsilci sorusu (maskeli)
    questions: int
    people: int
    not_found: int


class LogoutOut(OutModel):
    logout_url: str


class MetricsOut(OutModel):
    requests: int
    failed: int
    prompt_tokens: int
    completion_tokens: int
    tokens: int
    spend: float


class UsageDayOut(OutModel):
    day: date
    metrics: MetricsOut
    by_model: dict[str, int]          # model takma adı → istek sayısı
    by_key: dict[str, int] = {}       # anahtar adı → istek sayısı (portal sohbet / gömme birer satır)


class NamedUsageOut(OutModel):
    name: str
    kind: UsageKind
    metrics: MetricsOut
    ref: str | None = None            # asistanlarda slug (Analitik'te asistan görünümü)


GuardrailAction = Literal["MASK", "BLOCK"]


# --- REST API bağlantısı (ADR-051) ---
ApiAuth = Literal["none", "bearer", "api_key_header", "api_key_query", "basic"]


# --- operatör konsolu (ADR-029) ------------------------------------------------------------------------


# --- asistan sağlığı (ADR-031) --------------------------------------------------------------------------

class AssistantHealthOut(OutModel):
    slug: str
    name: str
    runs: int
    answered: int
    not_found: int                    # dayanak bulunamadı ("bulamadım" cevabı) — hata değil, doküman eksiği
    errors: int
    avg_ms: int
    p95_ms: int                       # en yavaş %5'in sınırı
    avg_context_tokens: int           # ortalama tahmini bağlam (token) — KV cache baskısı (ADR-032)
    windowed: int                     # geçmişi bütçeye sığmayıp kırpılan koşu sayısı
    errors_by_category: dict[str, int]   # limit | guard | context | timeout | model | search | internal
    liked: int = 0                    # 👍 / 👎 (ADR-036/038); içerik yok
    disliked: int = 0


class ReliabilityOut(OutModel):
    reason: str                       # DG: ajan katmanının yakaladığı sorun (empty, fabricated_approval, …)
    count: int                        # bu nedenle yeniden denenen model turu


class GuardBlocksOut(OutModel):
    rule: str                         # TCKN, IBAN… ya da "word" (kelime listesi; kelime asla)
    count: int


class ConnectionHealthOut(OutModel):
    connection: str
    calls: int
    failed: int
    failures_by_reason: dict[str, int]   # unreachable | tool_error | timeout


class RecentErrorOut(OutModel):
    started_at: datetime
    assistant_slug: str
    assistant_name: str
    error_code: str
    error_category: str
    guard_rule: str | None
    request_id: str | None            # destek referansı (kullanıcının gördüğü istek kimliği)
    run_id: UUID | None = None        # koşu izi (ADR-050)


class HealthDayOut(OutModel):
    slug: str
    day: date
    runs: int
    errors: int
    not_found: int
    p95_ms: int


class AssistantHealthReportOut(OutModel):
    start: date
    end: date
    retention_days: int
    assistants: list[AssistantHealthOut]
    guard_blocks: list[GuardBlocksOut]
    connections: list[ConnectionHealthOut]
    recent_errors: list[RecentErrorOut]
    daily: list[HealthDayOut] = []    # asistan × gün (Analitik ısı haritası)
    pending_candidates: int = 0       # kurumda bekleyen değerlendirme adayı
    reliability: list[ReliabilityOut] = []   # DG: yakalanıp yeniden denenen sorunlar (neden başına)


class RatingDayOut(OutModel):
    day: date
    up: int
    down: int


class AssistantInsightsOut(OutModel):
    assistant_id: UUID | None                 # yerleşik asistanda yok
    slug: str
    name: str
    start: date
    end: date
    totals: MetricsOut
    daily: list[UsageDayOut]
    health: AssistantHealthOut | None
    guard_blocks: list[GuardBlocksOut]
    connections: list[ConnectionHealthOut]
    recent_errors: list[RecentErrorOut]
    evals: list[EvalScoreOut]                 # son değerlendirmeler, en yeni önce
    reliability: list[ReliabilityOut] = []    # DG: yakalanıp yeniden denenen sorunlar (neden başına)
    retention_days: int                       # koşu özeti saklama (sağlık bölümünün en çok geriye bakışı)
    topics_enabled: bool
    topics: list[QuestionTopicOut]
    topics_computed_at: datetime | None
    satisfaction: "SatisfactionOut"
    builtin: bool = False                     # genel / doküman asistanı: değerlendirme ve soru konuları yok
    satisfaction_daily: list[RatingDayOut] = []
    health_daily: list["HealthDayOut"] = []


# --- Kendini iyileştiren döngü (ADR-036) ----------------------------------------------------------------


class SatisfactionOut(OutModel):
    up: int
    down: int
    reasons: dict[str, int]           # yalnızca olumsuz geri bildirim nedenleri, sayı
    pending_candidates: int           # paylaşılmış, yöneticinin bakmadığı geri bildirim


# --- Kurum SSO'su (ADR-034) ------------------------------------------------------------------------------

class SsoConfigOut(OutModel):
    protocol: Literal["oidc", "saml"]
    provider: Literal["entra", "adfs", "google", "okta", "other"]
    metadata_url: str
    client_id: str | None
    has_secret: bool                  # sır hiçbir zaman dönmez; onaylanınca veritabanından da silinir
    domain: str
    domain_verified: bool
    email_claim: str
    group_claim: str
    submitted_by: str | None
    submitted_at: datetime | None
    reviewed_at: datetime | None
    review_note: str | None


AssistantInsightsOut.model_rebuild()




class UseAccessIn(BaseModel):
    """Yalnızca kullanır kademesi olan ürünlerin grupları (YT3 K1, K9: kurulu ajan, bağlantı, ses): boş liste =
    kurumdaki herkes. Sınır `resource_groups_max` (serviste); grup yolu biçimi koleksiyon / asistan kuralıyla aynı."""
    allowed_groups: list[str] = Field(default_factory=list[str], max_length=200)
