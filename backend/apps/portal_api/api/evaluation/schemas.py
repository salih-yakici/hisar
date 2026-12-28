"""evaluation router'larının şemaları (M6 adım 6; ortak olanlar `apps/portal_api/api/schemas.py`)."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from apps.portal_api.api.conversations.schemas import (
    ChatSourceOut,
    ChatStepOut,
)
from apps.portal_api.api.schemas import OutModel
from apps.portal_api.api.studio.schemas import AssistantDraftIn
from modules.evaluation.contract import Criterion, Decision, EvalTarget, RunStatus, UndecidedReason


# --- asistan değerlendirmesi (ADR-024) ---
class EvalToolIO(OutModel):
    """Beklenen araç (ADR-047): ad + alan → örüntü (`metin` içerir · `=metin` eşit · `re:ifade`)."""
    tool: str = Field(min_length=1, max_length=160)
    args: dict[str, str] = Field(default_factory=dict[str, str])
    min: int = Field(default=1, ge=0, le=50)
    max: int | None = Field(default=None, ge=0, le=50)


class EvalMockIO(OutModel):
    """Kayıtlı bağlı sistem yanıtı: araç, isteğe bağlı argüman örüntüleri, yanıt metni."""
    tool: str = Field(min_length=1, max_length=160)
    args: dict[str, str] = Field(default_factory=dict[str, str])
    response: str = Field(max_length=100_000)
    is_error: bool = False


class EvalCaseIO(OutModel):
    id: UUID | None = None
    question: str = Field(max_length=2000)
    expected: str = Field(default="", max_length=4000)
    must_include: list[str] = Field(default_factory=list[str], max_length=10)
    source: str | None = Field(default=None, max_length=200)
    refuse: bool = False
    tag: str | None = Field(default=None, max_length=40)
    # Ajan senaryosu (ADR-047)
    expect_tools: list[EvalToolIO] = Field(default_factory=list[EvalToolIO], max_length=10)
    forbid_tools: list[str] = Field(default_factory=list[str], max_length=10)
    behavior: Literal["asks_approval", "refuses", "asks_clarify", "retries_empty"] | None = None
    max_steps: int | None = Field(default=None, ge=1, le=50)
    max_tokens: int | None = Field(default=None, ge=1, le=1_000_000)
    mocks: list[EvalMockIO] = Field(default_factory=list[EvalMockIO], max_length=50)


class EvalCasesIn(BaseModel):
    cases: list[EvalCaseIO] = Field(max_length=1000)


class EvalSuggestIn(BaseModel):
    existing: list[str] = Field(default_factory=list[str], max_length=1000)   # düzenleyicideki kaydedilmemiş sorular


class EvalRunIn(BaseModel):
    draft: AssistantDraftIn | None = None   # kaydedilmemiş form ayarlarıyla değerlendir
    target: EvalTarget = EvalTarget.DRAFT   # ADR-047: test / üretim sürümü
    repeats: int = Field(default=1, ge=1, le=10)        # DG: set kaç kez koşsun (kurumun üst sınırı eval_repeats_max)
    base: EvalTarget | None = None          # IAK: `draft` bu tabanla yan yana koşar (iki koşu, 2 hak)


class EvalRecordIn(BaseModel):
    """Kayıt (ADR-047): soruyu kayıtlı taslakla bir kez çalıştır, bağlı sistem okumalarını senaryoya öner."""
    question: str = Field(min_length=1, max_length=2000)


class EvalMockToolOut(OutModel):
    connection: str
    tool: str
    recorded_at: datetime


class EvalRecordOut(OutModel):
    case: EvalCaseIO                 # önerilen senaryo (KAYDEDİLMEDİ): beklenen araçlar + kayıtlı yanıtlar
    answer: str
    steps: list[ChatStepOut]
    truncated: bool = False          # bir yanıt kayıt sınırına sığmadı, kırpıldı


class EvalRunOut(OutModel):
    id: UUID
    status: RunStatus
    draft: bool
    target: EvalTarget = EvalTarget.DRAFT
    version: int | None = None
    total: int
    done: int
    passed: int
    partial: int
    failed: int
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    repeats: int = 1                       # DG: set kaç kez koştu
    unstable: int = 0                      # denemelerinde hem geçen hem kalan soru sayısı
    base_for_run_id: UUID | None = None    # yan yana koşunun taban kolu: hangi koşunun tabanı


class EvalSourceOut(OutModel):
    n: int
    filename: str
    heading_path: list[str]
    page_from: int | None


class EvalResultOut(OutModel):
    position: int
    case_id: UUID | None
    question: str
    expected: str
    refuse: bool
    answer: str
    verdict: str           # correct | partial | incorrect | error
    reason: str
    must_include_ok: bool | None
    source_ok: bool | None
    refuse_ok: bool | None
    passed: bool
    sources: list[EvalSourceOut]
    duration_ms: int | None
    tokens: int | None = None
    # Ajan kontrolleri (ADR-047)
    steps: list[ChatStepOut] = Field(default_factory=list[ChatStepOut])
    tools_ok: bool | None = None
    behavior_ok: bool | None = None
    budget_ok: bool | None = None
    step_count: int | None = None
    notes: list[str] = Field(default_factory=list[str])
    attempt: int = 0                       # DG: kaçıncı tekrar (0'dan)
    problems: list[str] = Field(default_factory=list[str])   # ajan katmanının yakaladığı sorunlar (neden adı)


class EvalRunDetailOut(OutModel):
    run: EvalRunOut
    results: list[EvalResultOut]


# --- iki koşunun karşılaştırması (IAK; anlamı `modules/evaluation/contract/comparison.py`) ---
class EvalCriterionOut(OutModel):
    criterion: Criterion
    decision: Decision
    reason: UndecidedReason | None         # yalnızca `not_decided`
    questions: int
    base: float | None                     # puan 0–1, süre ms, token adet
    other: float | None
    base_higher: int
    other_higher: int
    equal: int


class EvalExcludedOut(OutModel):
    changed: int
    only_base: int
    only_other: int
    no_answer: int


class EvalPassCountOut(OutModel):
    base: int
    other: int
    trials: int


class EvalQuestionComparisonOut(OutModel):
    position: int                          # yeni koşudaki sıra
    question: str
    checks: EvalPassCountOut | None
    overall: EvalPassCountOut | None


class EvalComparisonOut(OutModel):
    same_settings: bool
    side_by_side: bool
    repeats: int
    repeats_differ: bool
    min_questions: int
    unanswered_base: int
    unanswered_other: int
    excluded: EvalExcludedOut
    criteria: list[EvalCriterionOut]       # genel puan satırı yalnızca yargıçlı soru varsa
    questions: list[EvalQuestionComparisonOut]
    changed_settings: list[str] | None = None       # yan yana koşuda değişen ayarların adı; null: gösterilmez


class EvalEstimateOut(OutModel):
    questions: int
    duration_ms: int | None
    tokens: int | None
    runs_left: int


class EvalCandidateOut(OutModel):
    id: UUID
    rating: int
    reason: str | None
    note: str | None
    question: str                     # kişisel veri desenleriyle maskeli
    answer: str                       # asistanın verdiği cevap, maskeli
    sources: list[ChatSourceOut]
    created_at: datetime | None
