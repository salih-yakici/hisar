"""Planla-yürüt (PY, docs/07 › Planla-yürüt): planın tipi, tek sunucu doğrulayıcısı, bütçe kararı ve dış görünümü. Saf.

Planlayıcının, gözden geçiricinin ve plan onayında düzenlemenin çıktısı aynı doğrulayıcıdan geçer (`build_steps`):
beceri kümesi, adım sınırı, bağımlılık, iş akışı sırası. Zorunluluk tanımın iş akışından türer; `status` ve `outcome`
sunucunun alanıdır, dışarıdan gelen değer okunmaz. Doğrulamadan geçmeyen girdi reddedilir (`PlanInvalidError`), sessizce
düzeltilmez. Adım kimliğini sunucu verir: başlamış bir adımın kimliği yeni adıma verilmez (onay kapsamı tekil).
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from enum import StrEnum
from typing import Any

from hisar_core.json_values import as_array, as_object, is_object
from modules.harness.domain.subtask import GENERAL
from modules.studio.contract import WorkflowStep

PLAN_TOOL = "write_todos"            # dış adım adı korunur (docs/03 › Çalıştırmalar; OS ölçümü bu adı okur)
STEP_CHARS = 200
EXPECTED_CHARS = 500
GOAL_CHARS = 300
ASSUMPTIONS_MAX, ASSUMPTION_CHARS = 5, 200
STEP_ID_PREFIX = "s"

PLAN_TOOL_SCHEMA: dict[str, Any] = {"type": "function", "function": {
    "name": PLAN_TOOL,
    "description": ("Çok adımlı işi planlayıp adım adım yürütür: plan çıkarılır, her adım ayrı ve temiz bağlamlı bir "
                    "alt ajanda koşar, sonuçlar sana döner. Ayrı adımlar, farklı kaynaklar ya da farklı yöntemler "
                    "gerektiren işte kullan; tek adımlı işte ve basit soruda kullanma. Sonuçlar dönünce son cevabı "
                    "sen yaz."),
    "parameters": {"type": "object", "properties": {
        "goal": {"type": "string", "description": "İşin hedefi, tek cümle"}}}}}


class PlanStatus(StrEnum):
    RUNNING, DONE, STOPPED, BUDGET, FAILED = "running", "done", "stopped", "budget", "failed"


class StepStatus(StrEnum):
    PENDING, IN_PROGRESS, COMPLETED = "pending", "in_progress", "completed"


class StepOutcome(StrEnum):
    DONE, PARTIAL, FAILED, NEEDS_USER = "done", "partial", "failed", "needs_user"


class StopReason(StrEnum):
    """Planın neden durduğu (koşu izi ve köke dönen sonuç; içeriksiz kod)."""
    NONE = ""
    PLANNER = "planner_failed"               # planlayıcı geçerli plan vermedi
    REQUIRED_OVER_LIMIT = "required_over_limit"   # zorunlu satır sayısı adım sınırını aşıyor
    REJECTED = "rejected"                    # kullanıcı plan onayını vermedi
    INVALID_EDIT = "invalid_edit"            # düzenlenen plan doğrulamadan geçmedi
    REVIEWER = "reviewer"                    # gözden geçirici durdurdu
    GOAL_MET = "goal_met"                    # gözden geçirici: istek kalan adımlar olmadan karşılandı (GNS)
    NEEDS_USER = "needs_user"                # adım kullanıcıdan bilgi istedi
    REQUIRED_FAILED = "required_failed"      # zorunlu adım başarısız
    STEPS = "steps"                          # bütçe: adım sayısı
    TIME = "time"                            # bütçe: süre
    TOKENS = "tokens"                        # bütçe: planın jetonu
    RUN_TOKENS = "run_tokens"                # koşunun jeton bütçesi
    CALLS = "calls"                          # koşunun araç çağrısı hakkı
    SUBTASKS = "subtasks"                    # koşunun alt görev sınırı


class DraftFailure(StrEnum):
    """Plan taslağı neden çıkmadı (yalnızca `agent.plan` kaydı, KDT2): kapalı kod, içerik taşımaz."""
    NO_TOOL_CALL = "no_tool_call"            # araç çağrısı yok (bozuk olanı da)
    OTHER_TOOL = "other_tool"                # `PlanDraft` yerine başka araç
    BAD_ARGUMENTS = "bad_arguments"          # çağrı var, argümanı bozuk
    READY_REJECTED = "ready_rejected"        # `ready: true` geçersiz sayıldı, taslak boş
    EMPTY_STEPS = "empty_steps"
    TEXT_TOO_LONG = "text_too_long"
    DEPENDENCY = "dependency"
    INVALID_STEPS = "invalid_steps"          # doğrulamanın kalan kuralları
    NO_CONVERSATION = "no_conversation"      # konuşma bulunamadı, planlayıcı çağrılmadı
    REQUIRED_OVER_LIMIT = "required_over_limit"


class ReviewResults(StrEnum):
    """Bütçe doluyken turun sonuçları gözden geçiriciye gitti mi (yalnızca `agent.plan` kaydı, KDT3): sunucunun kararı,
    içerik ve boyut taşımaz."""
    SENT = "sent"
    TOO_LARGE = "too_large"                  # sonuç vardı, bütçeye sığmadı
    NO_RESULTS = "no_results"                # gönderilecek sonuç yok (sonuçların hiç verilmediği koşular dahil)


class PlanInvalidError(ValueError):
    """Plan girdisi doğrulamadan geçmedi; ileti Türkçe (planlayıcıya düzeltme ipucu, kullanıcıya neden), loglanmaz.
    `code`: loga giden içeriksiz neden."""

    def __init__(self, message: str, code: DraftFailure = DraftFailure.INVALID_STEPS) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class PlanStep:
    id: str
    content: str
    skill: str = GENERAL
    expected: str = ""
    depends_on: tuple[str, ...] = ()
    required: bool = False
    row: int | None = None                   # iş akışı satırı (0 tabanlı); zorunluluk buradan
    status: StepStatus = StepStatus.PENDING
    outcome: StepOutcome | None = None
    revised: bool = False                    # metni araç çıktısı görülerek yazıldı (gözden geçirici ya da turun
    #                                          sonuçlarını gören planlayıcı): gömülüde metni gitmez
    output: str = ""                         # adımın köke dönen sonucu (veri; sonraki adıma ve köke)


@dataclass(frozen=True)
class Plan:
    goal: str
    steps: tuple[PlanStep, ...]
    assumptions: tuple[str, ...] = ()
    status: PlanStatus = PlanStatus.RUNNING
    reason: StopReason = StopReason.NONE
    next_id: int = 1                         # sıradaki adım kimliği (s<n>); hiç geri gitmez
    executed: int = 0                        # yürütülen adım (yeniden planlamayla eklenenler dahil)
    spent_s: float = 0.0
    tokens: int = 0
    wrote: bool = False                      # bir adım yazma yürüttü (kökün iletisi işaretli)
    unknown: bool = False                    # bir adımın yazmasının sonucu bilinmiyor (CY; aynı işaret yolu)

    def pending(self) -> tuple[PlanStep, ...]:
        return tuple(s for s in self.steps if s.status == StepStatus.PENDING)

    def done(self) -> tuple[PlanStep, ...]:
        return tuple(s for s in self.steps if s.status == StepStatus.COMPLETED)

    def to_dict(self) -> dict[str, Any]:
        """Checkpoint'e giden düz JSON (grafiğin durumu)."""
        return {**asdict(self), "steps": [{**asdict(s), "depends_on": list(s.depends_on)} for s in self.steps],
                "assumptions": list(self.assumptions)}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> Plan:
        """Checkpoint'teki düz JSON → plan (yalnızca `to_dict`'in yazdığı alanlar)."""
        return cls(str(d["goal"]), tuple(_step_of(as_object(s)) for s in as_array(d.get("steps"))),
                   tuple(str(a) for a in as_array(d.get("assumptions"))), PlanStatus(d["status"]),
                   StopReason(d.get("reason") or ""), int(d["next_id"]), int(d["executed"]), float(d["spent_s"]),
                   int(d["tokens"]), bool(d["wrote"]), bool(d.get("unknown")))


def _step_of(s: Mapping[str, Any]) -> PlanStep:
    row, outcome = s.get("row"), s.get("outcome")
    return PlanStep(str(s["id"]), str(s["content"]), str(s["skill"]), str(s["expected"]),
                    tuple(str(x) for x in as_array(s.get("depends_on"))), bool(s["required"]),
                    row if isinstance(row, int) else None, StepStatus(s["status"]),
                    StepOutcome(outcome) if outcome else None, bool(s["revised"]), str(s["output"]))


def required_rows(workflow: Sequence[WorkflowStep]) -> tuple[int, ...]:
    return tuple(i for i, w in enumerate(workflow) if w.required)


def _text(value: object, limit: int, label: str) -> str:
    text = " ".join(str(value or "").split())
    if not text:
        raise PlanInvalidError(f"{label} boş olamaz")
    if len(text) > limit:
        raise PlanInvalidError(f"{label} en çok {limit} karakter", DraftFailure.TEXT_TOO_LONG)
    return text


def _row(item: Mapping[str, Any], workflow: Sequence[WorkflowStep]) -> int | None:
    raw = item.get("workflow_row")
    if raw is None:
        return None
    if not isinstance(raw, int) or isinstance(raw, bool) or not 1 <= raw <= len(workflow):
        raise PlanInvalidError(f"iş akışı satırı 1–{len(workflow)} arasında olmalı")
    return raw - 1


def build_steps(raw: object, *, skills: Collection[str], workflow: Sequence[WorkflowStep],
                done: Sequence[PlanStep], keep: Mapping[str, PlanStep], max_new: int, next_id: int,
                trusted_rows: bool, mark_revised: bool = False) -> tuple[tuple[PlanStep, ...], int]:
    """Kalan adımların tek doğrulayıcısı: (adımlar, sıradaki kimlik). `done`: biten adımlar (değişmez). `keep`: henüz
    başlamamış adımlar kimliğiyle (kimliği ve iş akışı satırı korunur; zorunlu adım kimliğiyle yer almak zorunda,
    metni değiştirilemez; korunan adımın satırını yeni adım alamaz).
    `trusted_rows`: planlayıcı ve gözden geçirici `workflow_row` yazabilir; düzenlemede satır yalnızca kimlikten gelir.
    `mark_revised`: gözden geçirici: yeni ya da metni değişen adım işaretlenir. Araç adı, `required`, `status`,
    `outcome` gibi alanlar okunmaz."""
    items = [x for x in as_array(raw) if is_object(x)]
    if not items:
        raise PlanInvalidError("plan en az bir adım içermeli", DraftFailure.EMPTY_STEPS)
    if len(items) > max_new:
        raise PlanInvalidError(f"plan en çok {max_new} adım olabilir")
    known = {s.id for s in done}
    held = {s.row for s in keep.values() if s.row is not None}     # korunan adımın satırını yeni adım alamaz
    ids: dict[str, str] = {}                 # girdideki kimlik → sunucunun kimliği
    out: list[PlanStep] = []
    for item in items:
        content = _text(item.get("content"), STEP_CHARS, "Adım metni")
        skill = _skill(item, skills)
        given = str(item.get("id") or "").strip()
        if given in ids:
            raise PlanInvalidError("adım kimliği tekrar ediyor")
        kept = keep.get(given)
        if kept is not None and kept.required and kept.content != content:
            raise PlanInvalidError("zorunlu adımın metni değiştirilemez")
        step_id = kept.id if kept is not None else f"{STEP_ID_PREFIX}{next_id}"
        if kept is None:
            next_id += 1
        depends = _depends(item, ids, known)
        if given:
            ids[given] = step_id
        row = kept.row if kept is not None else _row(item, workflow) if trusted_rows else None
        if kept is None and row in held:
            raise PlanInvalidError("iş akışı satırı mevcut bir adımda; o adım kimliğiyle kalmalı")
        marked = kept.revised if kept is not None and kept.content == content else mark_revised
        out.append(PlanStep(step_id, content, skill, str(item.get("expected_output") or "").strip()[:EXPECTED_CHARS],
                            depends, row is not None and workflow[row].required, row, revised=marked))
    _check_rows([s.row for s in (*done, *out) if s.row is not None], workflow)
    dropped = [s.id for s in keep.values() if s.required and s.id not in {o.id for o in out}]
    if dropped:
        raise PlanInvalidError(f"zorunlu adım kimliğiyle yer almalı: {', '.join(dropped)}")
    return tuple(out), next_id


def _skill(item: Mapping[str, Any], skills: Collection[str]) -> str:
    skill = str(item.get("skill") or GENERAL).strip()
    if skill != GENERAL and skill not in skills:
        raise PlanInvalidError(f"bilinmeyen beceri; geçerli olanlar: {', '.join((*skills, GENERAL))}")
    return skill


def _depends(item: Mapping[str, Any], ids: Mapping[str, str], known: Collection[str]) -> tuple[str, ...]:
    """Bağımlılık yalnızca biten ya da bu listede önce gelen adıma (ileri başvuru ve döngü yok)."""
    out: list[str] = []
    for ref in (str(r).strip() for r in as_array(item.get("depends_on"))):
        target = ids.get(ref) or (ref if ref in known else None)
        if target is None:
            raise PlanInvalidError("bağımlılık yalnızca önceki adımlara olabilir", DraftFailure.DEPENDENCY)
        out.append(target)
    return tuple(dict.fromkeys(out))


def _check_rows(rows: list[int], workflow: Sequence[WorkflowStep]) -> None:
    """İş akışı adımları tanımdaki sırayla ve birer kez; zorunlu satırların hepsi planda."""
    if rows != sorted(set(rows)):
        raise PlanInvalidError("iş akışı adımları sırayla ve birer kez yer almalı")
    missing = [i + 1 for i in required_rows(workflow) if i not in rows]
    if missing:
        raise PlanInvalidError(f"zorunlu iş akışı adımı planda yok: {', '.join(map(str, missing))}. satır")


def clean_assumptions(raw: object) -> tuple[str, ...]:
    """Varsayımlar (metin listesi): boşlar atılır, uzunluk ve sayı kesilir (gösterim; plan yapısı değil)."""
    texts = (" ".join(str(x).split())[:ASSUMPTION_CHARS] for x in as_array(raw))
    return tuple(t for t in texts if t)[:ASSUMPTIONS_MAX]


def with_pending(plan: Plan, steps: tuple[PlanStep, ...], next_id: int) -> Plan:
    """Kalan adımlar yenisiyle değişir (biten adımlar aynı)."""
    return replace(plan, steps=(*plan.done(), *steps), next_id=next_id)


@dataclass(frozen=True)
class PlanBudget:
    """Kurum kısıtları (PY): adım, süre (sn), jeton; koşunun toplam sınırları (0 = yok). Süre ayrıca oturumun kalan
    ömrüyle kırpılır (`over_budget`)."""
    steps: int
    seconds: float
    tokens: int
    run_tokens: int = 0
    calls: int = 0
    subtasks: int = 0


def over_budget(plan: Plan, budget: PlanBudget, *, session_left: float, run_tokens: int, calls: int,
                subtasks: int) -> StopReason | None:
    """Her adımdan önce: hangi sınır doldu (yoksa None). Adım sayısı yürütülenleri sayar; süre planın harcadığı ve
    oturumun kalan ömrü (`session_left`); koşunun sınırları bütün plan adımlarını kapsar (koşudan sayılır)."""
    checks = ((plan.executed >= budget.steps, StopReason.STEPS),
              (min(budget.seconds - plan.spent_s, session_left) <= 0, StopReason.TIME),
              (plan.tokens >= budget.tokens, StopReason.TOKENS),
              (bool(budget.run_tokens) and run_tokens >= budget.run_tokens, StopReason.RUN_TOKENS),
              (bool(budget.calls) and calls >= budget.calls, StopReason.CALLS),
              (bool(budget.subtasks) and subtasks >= budget.subtasks, StopReason.SUBTASKS))
    return next((reason for hit, reason in checks if hit), None)


def required_missed(plan: Plan | None, workflow: Sequence[WorkflowStep]) -> bool:
    """Tanımın zorunlu satırlarından biri sonuçla bitmedi mi (plan yok, reddedildi, durdu, başarısız)."""
    wanted = set(required_rows(workflow))
    if not wanted:
        return False
    ok = {s.row for s in (plan.steps if plan else ()) if s.status == StepStatus.COMPLETED
          and s.outcome in (StepOutcome.DONE, StepOutcome.PARTIAL)}
    return not wanted <= ok


def todo_items(plan: Plan, *, embed: bool) -> list[dict[str, Any]]:
    """Dış adım biçimi (`write_todos`): `content`, `status` aynen; eklemeler `id`, `skill`, `depends_on`, `required`,
    `outcome`. Gömülü pencerede araç çıktısı görülerek yazılan madde metni (`revised`) gitmez (security koşul 8)."""
    return [{"content": "" if embed and s.revised else s.content, "status": str(s.status), "id": s.id,
             "skill": s.skill, "depends_on": list(s.depends_on), "required": s.required,
             **({"outcome": str(s.outcome)} if s.outcome else {})} for s in plan.steps]


def plan_arguments(plan: Plan, *, embed: bool, sealed: bool = False) -> dict[str, Any]:
    """Plan adımının ve plan onay kartının argümanları; varsayımlar gömülü pencerede gitmez (cevapta görünür).
    Mühürlü asistanda (`sealed`, MP 4b) beceri adı ve varsayımlar gitmez."""
    todos = todo_items(plan, embed=embed)
    shown: dict[str, Any] = {"todos": [{k: v for k, v in t.items() if k != "skill"} for t in todos] if sealed
                             else todos}
    if plan.assumptions and not embed and not sealed:
        shown["assumptions"] = list(plan.assumptions)
    return shown
