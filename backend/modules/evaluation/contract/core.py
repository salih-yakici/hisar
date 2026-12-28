"""evaluation sözleşmesinin çekirdeği: kayıtlar, portlar, servis sözleşmesi. Diğer modüller yalnızca
`modules.evaluation.contract` import eder (paket; örüntüler `patterns.py`)."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from hisar_core.identity import Principal
from hisar_core.resource_access import Grants
from modules.evaluation.contract.comparison import Comparison, EvalEstimate
from modules.studio.contract import Definition

BEHAVIORS = ("asks_approval", "refuses", "asks_clarify", "retries_empty")

# İş akışı (H17): portal-api süreç içi işçisinde. Ad değişikliği kuyruk boşaltılarak dağıtılır (ADR-096)
EVAL_QUEUE, EVAL_WORKFLOW = "evaluation.eval", "evaluation.eval"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


ACTIVE = (RunStatus.QUEUED, RunStatus.RUNNING)


class EvalTarget(StrEnum):
    """Değerlendirilen (ADR-047): formdaki taslak | test sürümü | yayındaki sürüm."""
    DRAFT = "draft"
    TEST = "test"
    PRODUCTION = "production"


TARGETS = tuple(EvalTarget)


class Verdict(StrEnum):
    CORRECT = "correct"
    PARTIAL = "partial"
    INCORRECT = "incorrect"
    ERROR = "error"               # asistan ya da yargıç cevap veremedi


@dataclass(frozen=True)
class ToolExpectation:
    """Beklenen araç: adı (bkz. aşağıda `tool_matches`), alan → örüntü, en az / en çok çağrı."""
    tool: str
    args: dict[str, str] = field(default_factory=dict[str, str])
    min: int = 1
    max: int | None = None


@dataclass(frozen=True)
class MockSpec:
    """Kayıtlı bağlı sistem yanıtı (soru başına): araç, isteğe bağlı argüman örüntüleri, yanıt metni."""
    tool: str
    response: str
    args: dict[str, str] = field(default_factory=dict[str, str])
    is_error: bool = False


@dataclass(frozen=True)
class EvalCase:
    question: str
    expected: str = ""
    must_include: tuple[str, ...] = ()
    source: str | None = None
    refuse: bool = False
    tag: str | None = None
    id: UUID | None = None
    expect_tools: tuple[ToolExpectation, ...] = ()
    forbid_tools: tuple[str, ...] = ()
    behavior: str | None = None
    max_steps: int | None = None
    max_tokens: int | None = None
    mocks: tuple[MockSpec, ...] = ()

    @property
    def agentic(self) -> bool:
        return bool(self.expect_tools or self.forbid_tools or self.behavior or self.max_steps or self.max_tokens)

    @property
    def judged(self) -> bool:
        """Yargıç yalnızca beklenen cevap / ifade / "cevabı yok" varsa (ajan sorusu yargıçsız olabilir)."""
        return bool(self.expected or self.must_include or self.refuse)


@dataclass(frozen=True)
class RunActor:
    """Koşuyu başlatan: işçi aynı yetkiyle (aynı gruplar, aynı rol) asistanı çağırır."""
    subject: str
    role: str
    groups: tuple[str, ...]
    user_id: UUID | None = None


@dataclass(frozen=True)
class EvalRun:
    id: UUID
    assistant_id: UUID
    status: RunStatus
    draft: dict[str, Any] | None
    actor: RunActor
    total: int
    done: int = 0
    passed: int = 0
    partial: int = 0
    failed: int = 0
    error: str | None = None
    created_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    target: EvalTarget = EvalTarget.DRAFT
    version: int | None = None        # test / üretimde çalışan sürüm
    repeats: int = 1                  # DG: set kaç kez koştu (soru başına oran ve kararsızlık)
    unstable: int = 0                 # denemelerinde hem geçen hem kalan soru sayısı
    fingerprint: str | None = None    # hangi ayarla koştu (yayın kuralları ADR-043, karşılaştırma)
    base_for_run_id: UUID | None = None   # yalnızca yan yana koşunun taban kolunda: formdaki ayarla koşan kol


@dataclass(frozen=True)
class CaseResult:
    position: int
    case_id: UUID | None
    question: str
    expected: str
    refuse: bool
    answer: str
    verdict: Verdict
    reason: str
    must_include_ok: bool | None
    source_ok: bool | None
    refuse_ok: bool | None
    passed: bool
    sources: tuple[dict[str, Any], ...] = ()
    duration_ms: int | None = None
    tokens: int | None = None
    steps: tuple[dict[str, Any], ...] = ()  # araç, argüman, sonuç işaretleri (müşteri verisi, RLS; loglanmaz)
    tools_ok: bool | None = None
    behavior_ok: bool | None = None
    budget_ok: bool | None = None
    step_count: int | None = None
    notes: tuple[str, ...] = ()
    attempt: int = 0                      # DG: kaçıncı tekrar (0'dan)
    problems: tuple[str, ...] = ()        # ajan katmanının yakaladığı sorunlar (neden adı, içerik değil)


@dataclass(frozen=True)
class LastEval:
    """Son biten değerlendirme: skor (geçen / toplam) ve hangi taslakla koştuğu (yayın kuralları, ADR-043)."""
    score: int                            # 0–100
    fingerprint: str | None
    finished_at: datetime | None


@dataclass(frozen=True)
class RunDetail:
    run: EvalRun
    results: list[CaseResult]


@dataclass(frozen=True)
class Recording:
    """Kayıt sonucu (ADR-047): önerilen senaryo (kaydedilmedi), cevap, adımlar (`CaseResult.steps` biçimi)."""
    case: EvalCase
    answer: str
    steps: tuple[dict[str, Any], ...]
    truncated: bool


class EvalRecords(Protocol):
    """Çağıranın açık transaction'ında (kiracı bağlamı RLS ile) okuma ve ekleme."""

    async def cases(self, assistant_id: UUID) -> list[EvalCase]: ...

    async def mock_tools(self, assistant_id: UUID) -> list[dict[str, Any]]:
        """Kayıtlı araç şemaları: connection, tool, description, input_schema, recorded_at."""
        ...

    async def latest_done(self, assistant_id: UUID) -> LastEval | None:
        """Yan yana koşunun taban kolu sayılmaz (yayın kapısı)."""
        ...

    # OT O3 kapısı: bu parmak iziyle (yayındaki sürüm) biten son değerlendirme ve o koşunun soru seti (anlık görüntü)
    async def latest_done_matching(self, assistant_id: UUID, fingerprint: str) -> EvalRun | None: ...

    async def run_cases(self, run_id: UUID) -> list[EvalCase]: ...

    async def scored_runs(self, assistant_id: UUID, limit: int) -> list[EvalRun]:
        """Kayıtlı taslak ya da sürümle biten koşular, en yeni önce; formdaki ayarla koşanlar ve yan yana koşunun taban
        kolu yok. Sınır süzgeçten sonra uygulanır."""
        ...

    async def add_case(self, assistant_id: UUID, case: EvalCase, limit: int) -> list[EvalCase]:
        """Sete bir soru ekler (doğrulanır); aynı soru varsa `eval_case_duplicate` (409). Güncel seti döner."""
        ...

    async def assistant_ids(self) -> set[UUID]:
        """Değerlendirme verisinin bağlı olduğu asistanlar (yetim bağ göstergesi, ANAYASA §2)."""
        ...


# (açık transaction, kiracı) → EvalRecords. Transaction çağıranın veritabanı oturumudur.
EvalRecordsFor = Callable[[Any, UUID], EvalRecords]


# --- Barındıran sürecin uyguladığı portlar (H19) ----------------------------------------------------------------
# Asistanın bilgisi (studio) ve değerlendirme kanalında çalıştırılması. Bugün portal-api'de: studio deposu (aynı
# transaction) ve kurumun portal anahtarı (harcama kurum takımına, dakikalık sınır ortak, sağlık ölçüsüne girmez).
# H20'de platform anahtar sözleşmesiyle `AssistantProbe` harness `Runs` ile uygulanır (ANAYASA §15.23).

@dataclass(frozen=True)
class EvalAssistant:
    """Değerlendirmenin asistandan bildiği (studio): bağlı koleksiyonlar, taslak ve ortam sürümleri."""
    id: UUID
    collection_ids: tuple[UUID, ...]
    draft_fingerprint: str | None
    test_version: int | None
    published_version: int | None
    grants: Grants = Grants()            # YT3 kademe grupları: kullanamayana asistan yok (404)


class AssistantFacts(Protocol):
    async def get(self, assistant_id: UUID) -> EvalAssistant | None: ...

    async def version_fingerprint(self, assistant_id: UUID, version: int) -> str | None: ...

    async def version_definition(self, assistant_id: UUID, version: int) -> tuple[Definition, list[UUID]] | None:
        """O yayın sürümünün tanımı ve koleksiyonları; bu asistanın böyle bir sürümü yoksa None."""
        ...

    async def draft(self, assistant_id: UUID) -> tuple[Definition, list[UUID]] | None:
        """Kayıtlı taslak: tanım ve bağlı koleksiyonlar."""
        ...


@dataclass(frozen=True)
class ProbeReply:
    """Asistanın değerlendirme cevabı. `steps` ve `sources` `CaseResult` biçiminde; `recorded` kayıt kipinde okunan
    bağlı sistem yanıtları (ADR-047)."""
    answer: str
    sources: tuple[dict[str, Any], ...] = ()
    steps: tuple[dict[str, Any], ...] = ()
    tokens: int | None = None
    recorded: tuple[dict[str, Any], ...] = ()
    problems: tuple[str, ...] = ()        # DG: ajan katmanının bu cevapta yakaladığı sorunlar


class AssistantProbe(Protocol):
    async def ask(self, actor: Principal, assistant_id: UUID, question: str,
                  draft: tuple[Definition, list[UUID]] | None = None, version: int | None = None,
                  eval_data: dict[str, Any] | None = None, *, record: bool = False) -> ProbeReply:
        """Değerlendirme kanalı: `eval_data` kayıtlı bağlı sistem yanıtları (koşu dış sisteme gitmez), `record`
        kayıt kipi (okumalar canlı). Hata `AppError`; dakikalık sınır `rate_limited`."""
        ...

    async def judge(self, actor: Principal, system: str, prompt: str) -> str:
        """inference `judge` rolü, sıcaklık 0."""
        ...

    async def complete(self, actor: Principal, role: str, system: str, prompt: str, temperature: float) -> str:
        """Tek seferlik model çağrısı (soru önerisi); `role` model rolü (kural 3)."""
        ...


class Evaluations(Protocol):
    """Değerlendirme işlemleri; hepsi owner/admin. Hata `AppError` (koduyla)."""

    async def cases(self, actor: Principal, assistant_id: UUID) -> list[EvalCase]: ...

    async def replace_cases(self, actor: Principal, assistant_id: UUID, raw: list[EvalCase]) -> list[EvalCase]: ...

    async def import_cases(self, actor: Principal, assistant_id: UUID, filename: str, data: bytes) -> list[EvalCase]:
        """Dosyayı okur, KAYDETMEZ."""
        ...

    async def suggest(self, actor: Principal, assistant_id: UUID, existing: list[str]) -> list[EvalCase]:
        """Bağlı dokümanlardan aday sorular, KAYDETMEZ."""
        ...

    async def start(self, actor: Principal, assistant_id: UUID,
                    draft: tuple[Definition, list[UUID]] | None = None, target: EvalTarget = EvalTarget.DRAFT,
                    repeats: int = 1, base: EvalTarget | None = None) -> EvalRun:
        """`base` verilirse formdaki taslak o ayarla yan yana koşar: iki bağlı koşu, tek iş, 2 hak. Dönen formun
        koludur."""
        ...

    async def estimate(self, actor: Principal, assistant_id: UUID, repeats: int) -> EvalEstimate: ...

    async def record(self, actor: Principal, assistant_id: UUID, question: str) -> Recording: ...

    async def mock_tools(self, actor: Principal, assistant_id: UUID) -> list[dict[str, Any]]: ...

    async def runs(self, actor: Principal, assistant_id: UUID) -> list[EvalRun]: ...

    async def detail(self, actor: Principal, assistant_id: UUID, run_id: UUID) -> RunDetail: ...

    async def compare(self, actor: Principal, assistant_id: UUID, base_run: UUID, other_run: UUID) -> Comparison:
        """Biten iki koşu, soru başına (IAK): `base_run` eski, `other_run` yeni kol."""
        ...

    async def cancel(self, actor: Principal, assistant_id: UUID, run_id: UUID) -> EvalRun: ...


# Olay tüketicisi (HS): DBOS iş akışı adı; abone listesi süreçte (portal-api)
ON_ASSISTANT_DELETED = "evaluation.on_assistant_deleted"
# İş akışı sınıfları (ADR-096): DBOS sınıf adı; üretici istemci iş akışı adını bununla sınıfa ve örneğe çözer
EVAL_CLASS = "evaluation.eval"
EVENTS_CLASS = "evaluation.events"
WORKFLOW_CLASSES: Mapping[str, str] = {EVAL_WORKFLOW: EVAL_CLASS, ON_ASSISTANT_DELETED: EVENTS_CLASS}
