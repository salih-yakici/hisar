"""evaluation sözleşmesi (H19, ADR-058): öteki modüller ve süreçler yalnızca bunu kullanır (B2).

- `Evaluations`: değerlendirme işlemleri (set, koşu, kayıt, okuma) — portal router'ı.
- `EvalRecords`: çağıranın açık transaction'ında okuma / ekleme (studio yayın kapısı, içgörü, geri bildirim adayı,
  bağımlılık uyarısı). `AuditLogFor` deseni (platform): kayıt işlemle birlikte yazılır ya da geri alınır.
- Yayın kapısının eşik karşılaştırması studio'dadır; burası yalnızca sonucu (`LastEval`) verir.
- İş akışı adları: koşu DBOS'ta yalnızca kimlikle (§2).
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from modules.studio.contract import Definition

TARGETS = ("draft", "test", "production")
BEHAVIORS = ("asks_approval", "refuses", "asks_clarify", "retries_empty")

# İş akışı (H17): portal-api süreç içi işçisinde; ad korunur (kuyruktaki işler aynı adla kurtarılır)
EVAL_QUEUE, EVAL_WORKFLOW = "eval", "studio.eval"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


ACTIVE = (RunStatus.QUEUED, RunStatus.RUNNING)


class Verdict(StrEnum):
    CORRECT = "correct"
    PARTIAL = "partial"
    INCORRECT = "incorrect"
    ERROR = "error"               # asistan ya da yargıç cevap veremedi


@dataclass(frozen=True)
class ToolExpectation:
    """Beklenen araç: adı (bkz. aşağıda `tool_matches`), alan → örüntü, en az / en çok çağrı."""
    tool: str
    args: dict[str, str] = field(default_factory=dict)
    min: int = 1
    max: int | None = None


@dataclass(frozen=True)
class MockSpec:
    """Kayıtlı bağlı sistem yanıtı (soru başına): araç, isteğe bağlı argüman örüntüleri, yanıt metni."""
    tool: str
    response: str
    args: dict[str, str] = field(default_factory=dict)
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
    draft: dict | None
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
    target: str = "draft"             # taslak | test | production (ADR-047)
    version: int | None = None        # test / üretimde çalışan sürüm
    repeats: int = 1                  # DG: set kaç kez koştu (soru başına oran ve kararsızlık)
    unstable: int = 0                 # denemelerinde hem geçen hem kalan soru sayısı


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
    sources: tuple[dict, ...] = ()
    duration_ms: int | None = None
    tokens: int | None = None
    steps: tuple[dict, ...] = ()          # araç, argüman, sonuç işaretleri (müşteri verisi, RLS; loglanmaz)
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
    steps: tuple[dict, ...]
    truncated: bool


class EvalRecords(Protocol):
    """Çağıranın açık transaction'ında (kiracı bağlamı RLS ile) okuma ve ekleme."""

    async def cases(self, assistant_id: UUID) -> list[EvalCase]: ...

    async def mock_tools(self, assistant_id: UUID) -> list[dict]:
        """Kayıtlı araç şemaları: connection, tool, description, input_schema, recorded_at."""
        ...

    async def latest_done(self, assistant_id: UUID) -> LastEval | None: ...

    # OT O3 kapısı: bu parmak iziyle (yayındaki sürüm) biten son değerlendirme ve o koşunun soru seti (anlık görüntü)
    async def latest_done_matching(self, assistant_id: UUID, fingerprint: str) -> EvalRun | None: ...

    async def run_cases(self, run_id: UUID) -> list[EvalCase]: ...

    async def runs(self, assistant_id: UUID, limit: int) -> list[EvalRun]:
        """En yeni önce."""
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


class AssistantFacts(Protocol):
    async def get(self, assistant_id: UUID) -> EvalAssistant | None: ...

    async def version_fingerprint(self, assistant_id: UUID, version: int) -> str | None: ...


@dataclass(frozen=True)
class ProbeReply:
    """Asistanın değerlendirme cevabı. `steps` ve `sources` `CaseResult` biçiminde; `recorded` kayıt kipinde okunan
    bağlı sistem yanıtları (ADR-047)."""
    answer: str
    sources: tuple[dict, ...] = ()
    steps: tuple[dict, ...] = ()
    tokens: int | None = None
    recorded: tuple[dict, ...] = ()
    problems: tuple[str, ...] = ()        # DG: ajan katmanının bu cevapta yakaladığı sorunlar


class AssistantProbe(Protocol):
    async def ask(self, actor: Principal, assistant_id: UUID, question: str,
                  draft: tuple[Definition, list[UUID]] | None = None, version: int | None = None,
                  eval_data: dict | None = None, record: bool = False) -> ProbeReply:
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
                    draft: tuple[Definition, list[UUID]] | None = None, target: str = "draft",
                    repeats: int = 1) -> EvalRun: ...

    async def record(self, actor: Principal, assistant_id: UUID, question: str) -> Recording: ...

    async def mock_tools(self, actor: Principal, assistant_id: UUID) -> list[dict]: ...

    async def runs(self, actor: Principal, assistant_id: UUID) -> list[EvalRun]: ...

    async def detail(self, actor: Principal, assistant_id: UUID, run_id: UUID) -> RunDetail: ...

    async def cancel(self, actor: Principal, assistant_id: UUID, run_id: UUID) -> EvalRun: ...


# --- Araç argümanı örüntüleri (ADR-047; M3: hisar_core/patterns.py'den) ----------------------------------------
# Biçimler (değer metne çevrilir; sözlük / liste JSON): `düz metin` değerde geçer (büyük / küçük harf ve boşluk
# farkı yok sayılır), `=metin` birebir eşit, `re:ifade` düzenli ifade (büyük / küçük harf duyarsız). Düzenli ifade
# kullanıcı girdisidir: uzunluk sınırlı, iç içe niceleyici reddedilir, eşlenen değer kısaltılır.

PATTERN_MAX = 200
PATTERN_VALUE_MAX = 4000
# (…+)+, (…*)*, (…+){n} gibi: gruptan sonra niceleyici, grubun içinde de niceleyici
_NESTED = re.compile(r"\((?:[^()\\]|\\.)*[+*}](?:[^()\\]|\\.)*\)\s*[+*{]")


def _pattern_norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("İ", "i").replace("I", "ı").lower()
    return " ".join(text.split())


def pattern_text(value: object) -> str:
    if isinstance(value, str):
        return value[:PATTERN_VALUE_MAX]
    return json.dumps(value, ensure_ascii=False, sort_keys=True)[:PATTERN_VALUE_MAX]


# DG: argüman tipi — "sayı:" herhangi bir sayı, "sayı:=2" sayı ve 2; sprint kimliği gibi "2" (metin) ↔ 2 (sayı)
# farkını yakalar. Önek kaldırıldıktan sonra kalan, olağan örüntü olarak uygulanır.
TYPE_PREFIXES: dict[str, Callable[[object], bool]] = {
    "sayı:": lambda v: isinstance(v, int | float) and not isinstance(v, bool),
    "metin:": lambda v: isinstance(v, str),
    "dizi:": lambda v: isinstance(v, list),
    "nesne:": lambda v: isinstance(v, dict),
    "mantıksal:": lambda v: isinstance(v, bool),
}


def _type_prefix(pattern: str) -> tuple[Callable[[object], bool] | None, str]:
    for prefix, check in TYPE_PREFIXES.items():
        if pattern.startswith(prefix):
            return check, pattern[len(prefix):].strip()
    return None, pattern


def pattern_check(pattern: str, limit: int = PATTERN_MAX) -> str:
    """Kayıttan önce: biçim ve güvenlik denetimi; temiz örüntü döner."""
    p = str(pattern or "").strip()
    if not p or len(p) > limit:
        raise AppError("validation_error", 422, f"Örüntü 1–{limit} karakter olmalı")
    check, rest = _type_prefix(p)
    if check is not None:
        return p if not rest else p[: len(p) - len(rest)] + pattern_check(rest, limit)
    if p.startswith("re:"):
        body = p[3:]
        if _NESTED.search(body):
            raise AppError("validation_error", 422, f"Örüntü çok karmaşık (iç içe tekrar): {p[:60]}")
        try:
            re.compile(body)
        except re.error:
            raise AppError("validation_error", 422, f"Geçersiz düzenli ifade: {p[:60]}") from None
    return p


def pattern_matches(pattern: str, value: object) -> bool:
    check, rest = _type_prefix(pattern)
    if check is not None:
        return check(value) and (not rest or pattern_matches(rest, value))
    text = pattern_text(value)
    if pattern.startswith("re:"):
        try:
            return re.search(pattern[3:], text, re.IGNORECASE) is not None
        except re.error:
            return False
    if pattern.startswith("="):
        return _pattern_norm(text) == _pattern_norm(pattern[1:])
    return _pattern_norm(pattern) in _pattern_norm(text)


def args_match(expected: dict[str, str] | None, args: dict) -> bool:
    """Her beklenen alan örüntüsü argümanda karşılanır (alan yoksa eşleşmez). Boş beklenti → her argüman."""
    for name, pattern in (expected or {}).items():
        if name not in args or not pattern_matches(pattern, args[name]):
            return False
    return True


def tool_matches(expected: str, step_tool: str) -> bool:
    """Beklenen araç adı ↔ adım adı. Bağlı sistem adımı `mcp:<bağlantı>/<araç>`: araç adı ya da
    `<bağlantı adı>/<araç>` yazılabilir; yerleşik araçlar (search_documents, run_code) adıyla; alt asistan
    adımı `assistant:<kısa ad>` — `ask_assistant` ya da kısa adıyla. Büyük / küçük harf duyarsız."""
    e, s = expected.strip().lower(), step_tool.strip().lower()
    if e == s:
        return True
    if s.startswith("mcp:"):
        tail = s[4:]
        return e == tail.rsplit("/", 1)[-1] or tail.endswith("/" + e) or e == tail
    if s.startswith("assistant:"):
        return e in ("ask_assistant", s, s[len("assistant:"):])
    return False


def step_matches(expected: str, step_tool: str, ancestors: tuple[str, ...] | list[str] = ()) -> bool:
    """Beklenen araç, alt asistan yoluyla (ADR-054): `assistant:<ad>/<araç>` ya da
    `assistant:<a>/assistant:<b>/<araç>` —
    adım o alt asistan(lar)ın içinde olmalı (önekler adımın en yakın üst asistanları). Öneksiz: `tool_matches`."""
    rest, chain = expected.strip(), []
    while rest.lower().startswith("assistant:") and "/" in rest:
        head, rest = rest.split("/", 1)
        chain.append(head.strip().lower())
    if not chain:
        return tool_matches(expected, step_tool)
    tail = [a.strip().lower() for a in ancestors][-len(chain):]
    return tail == chain and tool_matches(rest, step_tool)


# Olay tüketicisi (HS): DBOS iş akışı adı; abone listesi süreçte (portal-api)
ON_ASSISTANT_DELETED = "evaluation.on_assistant_deleted"
