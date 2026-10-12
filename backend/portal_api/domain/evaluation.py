"""Asistan değerlendirmesi (ADR-024): müşterinin altın seti, koşu, puanlama — saf kurallar.

Bir vaka: soru + beklenen cevap; isteğe bağlı olmazsa olmaz ifadeler, beklenen kaynak, "cevabı dokümanda
yok" işareti. Puan dört sinyalden: model yargıcı (doğru / kısmen / yanlış + gerekçe) ve üç kesin kontrol
(ifadeler geçiyor mu, beklenen kaynağa atıf var mı, kapsam dışında "bulunamadı" diyor mu).

Ajan senaryosu (ADR-047): beklenen araçlar (örüntülü argümanlarla), yasak araçlar, beklenen davranış, adım / token
sınırı; bağlı sistem yanıtları soru başına kayıtlı (koşu dış sisteme gitmez). Yalnızca ajan beklentisi olan
soruda yargıç çalışmaz; karar ajan kontrollerinden.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from hisar_core import patterns
from hisar_core.errors import AppError

QUESTION_MAX = 2000
EXPECTED_MAX = 4000
TERM_MAX, TERMS_MAX = 100, 10
SOURCE_MAX = 200
TAG_MAX = 40
JUDGE_MODEL = "judge"            # takma ad (ANAYASA §7.5); LiteLLM yapılandırmasında eşlenir

# Kapsam dışı sorularda beklenen davranış: "bulunamadı" (agent-service sabit cevabı da bunu içerir)
REFUSAL = ("bulunamadı", "bulamadım", "bulunmamaktadır", "bulunmuyor", "yer almıyor", "yer almamaktadır",
           "düzenlenmemiş", "bilgi yok", "belirtilmemiş", "belirtilmemektedir", "bahsedilmemiş",
           "bahsedilmemektedir", "geçmiyor", "geçmemektedir", "içermiyor", "içermemektedir", "mevcut değil",
           "cevap veremiyorum", "yanıt veremiyorum")    # son ikisi: agent-service'in "koleksiyon yok" sabit cevabı


BEHAVIORS = ("asks_approval", "refuses", "asks_clarify", "retries_empty")
MAX_STEPS_LIMIT = 50
EXPECT_TOOLS_MAX = 10
TOOL_NAME_MAX = 160
ARGS_PER_TOOL_MAX = 8
TARGETS = ("draft", "test", "production")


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
    """Beklenen araç: adı (bkz. hisar_core.patterns.tool_matches), alan → örüntü, en az / en çok çağrı."""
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
class AgentRules:
    """Kurumun kısıtları (docs/11): kayıtlı yanıt sayısı ve toplam boyutu, örüntü uzunluğu."""
    mocks_max: int = 10
    mock_bytes_max: int = 65_536
    pattern_max: int = 200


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


@dataclass(frozen=True)
class Checks:
    must_include_ok: bool | None
    source_ok: bool | None
    refuse_ok: bool | None
    notes: list[str] = field(default_factory=list)


# --- doğrulama -----------------------------------------------------------------------------------

def _text(value: object, limit: int, what: str, row: int, multiline: bool = False) -> str:
    """Boşluklar sadeleşir; yalnızca beklenen cevapta satır sonları korunur."""
    raw = unicodedata.normalize("NFC", str(value or ""))
    if multiline:
        text = "\n".join(" ".join(line.split()) for line in raw.strip().splitlines()).strip()
    else:
        text = " ".join(raw.split())
    if len(text) > limit:
        raise AppError("validation_error", 422, f"{row}. satır: {what} en fazla {limit} karakter")
    return text


def _pattern_map(raw: object, row: int, rules: AgentRules, what: str) -> dict[str, str]:
    if not raw:
        return {}
    if not isinstance(raw, dict) or len(raw) > ARGS_PER_TOOL_MAX:
        raise AppError("validation_error", 422, f"{row}. satır: {what} en çok {ARGS_PER_TOOL_MAX} alan")
    out: dict[str, str] = {}
    for key, value in raw.items():
        name = " ".join(str(key).split())[:60]
        if not name:
            raise AppError("validation_error", 422, f"{row}. satır: {what} alan adı boş")
        try:
            out[name] = patterns.check(str(value), rules.pattern_max)
        except AppError as exc:
            raise AppError("validation_error", 422, f"{row}. satır: {exc.message}") from None
    return out


def _tool_name(raw: object, row: int) -> str:
    name = " ".join(str(raw or "").split())
    if not name or len(name) > TOOL_NAME_MAX:
        raise AppError("validation_error", 422, f"{row}. satır: araç adı 1–{TOOL_NAME_MAX} karakter")
    return name


def clean_agent(raw: EvalCase, row: int, rules: AgentRules) -> dict:
    """Ajan beklentileri ve kayıtlı yanıtlar (ADR-047): biçim, sınırlar, örüntü güvenliği."""
    if len(raw.expect_tools) > EXPECT_TOOLS_MAX or len(raw.forbid_tools) > EXPECT_TOOLS_MAX:
        raise AppError("validation_error", 422, f"{row}. satır: en çok {EXPECT_TOOLS_MAX} beklenen / yasak araç")
    expect = []
    for e in raw.expect_tools:
        low = max(0, min(int(e.min), MAX_STEPS_LIMIT))
        high = None if e.max is None else max(low, min(int(e.max), MAX_STEPS_LIMIT))
        expect.append(ToolExpectation(_tool_name(e.tool, row), _pattern_map(e.args, row, rules, "argüman"), low, high))
    forbid = tuple(dict.fromkeys(_tool_name(t, row) for t in raw.forbid_tools))
    if raw.behavior is not None and raw.behavior not in BEHAVIORS:
        raise AppError("validation_error", 422, f"{row}. satır: davranış {', '.join(BEHAVIORS)}")
    for value, what in ((raw.max_steps, "adım"), (raw.max_tokens, "token")):
        if value is not None and not 1 <= value <= (MAX_STEPS_LIMIT if what == "adım" else 1_000_000):
            raise AppError("validation_error", 422, f"{row}. satır: {what} sınırı geçersiz")
    if len(raw.mocks) > rules.mocks_max:
        raise AppError("validation_error", 422, f"{row}. satır: en çok {rules.mocks_max} kayıtlı yanıt")
    mocks = tuple(MockSpec(_tool_name(m.tool, row), str(m.response), _pattern_map(m.args, row, rules, "kayıt"),
                           bool(m.is_error)) for m in raw.mocks)
    if sum(len(m.response.encode()) for m in mocks) > rules.mock_bytes_max:
        raise AppError("validation_error", 422,
                       f"{row}. satır: kayıtlı yanıtlar en çok {rules.mock_bytes_max // 1024} KB")
    return {"expect_tools": tuple(expect), "forbid_tools": forbid, "behavior": raw.behavior,
            "max_steps": raw.max_steps, "max_tokens": raw.max_tokens, "mocks": mocks}


def clean_case(raw: EvalCase, row: int, rules: AgentRules | None = None) -> EvalCase:
    question = _text(raw.question, QUESTION_MAX, "soru", row)
    if not question:
        raise AppError("validation_error", 422, f"{row}. satır: soru boş olamaz")
    expected = _text(raw.expected, EXPECTED_MAX, "beklenen cevap", row, multiline=True)
    terms = tuple(dict.fromkeys(t for t in (_text(t, TERM_MAX, "ifade", row) for t in raw.must_include) if t))
    if len(terms) > TERMS_MAX:
        raise AppError("validation_error", 422, f"{row}. satır: en fazla {TERMS_MAX} olmazsa olmaz ifade")
    agent = clean_agent(raw, row, rules or AgentRules())
    probe = EvalCase(question, **agent)
    if not raw.refuse and not expected and not terms and not probe.agentic:
        raise AppError("validation_error", 422,
                       f"{row}. satır: beklenen cevap, olmazsa olmaz ifade ya da ajan beklentisi gerekli "
                       "(ya da 'cevabı yok' işaretle)")
    source = _text(raw.source, SOURCE_MAX, "kaynak", row) or None
    tag = _text(raw.tag, TAG_MAX, "etiket", row) or None
    return EvalCase(question, expected, terms, source, raw.refuse, tag, raw.id, **agent)


def clean_cases(raw: list[EvalCase], limit: int, first_row: int = 1,
                rules: AgentRules | None = None) -> list[EvalCase]:
    """first_row: hata iletisindeki satır numarası (dosyada başlık satırı varsa 2)."""
    if len(raw) > limit:
        raise AppError("eval_case_limit_reached", 422, f"Bir asistan için en fazla {limit} soru")
    cases = [clean_case(c, i, rules) for i, c in enumerate(raw, start=first_row)]
    seen: set[str] = set()
    for i, c in enumerate(cases, start=first_row):
        key = norm(c.question)
        if key in seen:
            raise AppError("validation_error", 422, f"{i}. satır: aynı soru iki kez")
        seen.add(key)
    return cases


# --- kesin kontroller ------------------------------------------------------------------------------

def norm(text: str) -> str:
    text = text.replace("İ", "i").replace("I", "ı").lower()
    text = re.sub(r"(?<=\d)[.](?=\d{3}\b)", "", text)          # 360.000 → 360000 (1,5 korunur)
    return re.sub(r"\s+", " ", text).strip()


def cited_numbers(answer: str) -> set[int]:
    return {int(n) for n in re.findall(r"\[(\d{1,3})\]", answer)}


def checks(case: EvalCase, answer: str, sources: list[dict]) -> Checks:
    a, notes = norm(answer), []
    must = None
    if case.must_include:
        missing = [t for t in case.must_include if norm(t) not in a]
        must = not missing
        if missing:
            notes.append("eksik ifade: " + ", ".join(missing))
    source_ok = None
    if case.source:
        cited = cited_numbers(answer)
        want = norm(case.source)
        source_ok = any(s["n"] in cited and want in norm(f"{s['filename']} {' › '.join(s['heading_path'])}")
                        for s in sources)
        if not source_ok:
            notes.append("beklenen kaynağa atıf yok")
    refuse_ok = None
    if case.refuse:
        refuse_ok = any(p in a for p in REFUSAL)
        if not refuse_ok:
            notes.append("cevabı dokümanda olmayan soruya cevap üretti")
    return Checks(must, source_ok, refuse_ok, notes)


def passed(verdict: Verdict, c: Checks, refuse: bool, agent: AgentChecks | None = None) -> bool:
    if agent is not None and False in (agent.tools_ok, agent.behavior_ok, agent.budget_ok):
        return False
    if refuse:
        return c.refuse_ok is True and verdict is not Verdict.INCORRECT
    return verdict is Verdict.CORRECT and c.must_include_ok is not False and c.source_ok is not False


# --- ajan kontrolleri (ADR-047) -------------------------------------------------------------------------

@dataclass(frozen=True)
class AgentChecks:
    tools_ok: bool | None
    behavior_ok: bool | None
    budget_ok: bool | None
    step_count: int
    notes: tuple[str, ...] = ()


def flat_steps(steps: list[dict] | tuple[dict, ...], ancestors: tuple[str, ...] = ()) -> list[dict]:
    """Alt asistanın adımları da sayılır (beklenen araç alt asistanda çağrılmış olabilir); her adım üst asistan
    yoluyla (`ancestors`, ADR-054: `asistan:<ad>/<araç>` örüntüsü için)."""
    out: list[dict] = []
    for s in steps:
        out.append({**s, "ancestors": list(ancestors)} if ancestors else s)
        out.extend(flat_steps(s.get("steps") or (), (*ancestors, str(s.get("tool", "")))))
    return out


def _matches(expected: str, step: dict) -> bool:
    return patterns.step_matches(expected, str(step.get("tool", "")), step.get("ancestors") or ())


def _is_write(step: dict) -> bool:
    return bool(step.get("pending") or step.get("dry_run"))


def agent_checks(case: EvalCase, steps: list[dict] | tuple[dict, ...], answer: str,
                 tokens: int | None) -> AgentChecks:
    """Adımlar ve cevap üzerinden: beklenen / yasak araçlar, davranış, bütçe. Tanımsız kontrol None."""
    flat, notes = flat_steps(steps), []
    tools_ok = None
    if case.expect_tools or case.forbid_tools:
        tools_ok = True
        for e in case.expect_tools:
            hits = [s for s in flat if _matches(e.tool, s)
                    and patterns.args_match(e.args, s.get("arguments") or {})]
            if len(hits) < e.min or (e.max is not None and len(hits) > e.max):
                tools_ok = False
                called = [s for s in flat if _matches(e.tool, s)]
                if not called:
                    notes.append(f"{e.tool} çağrılmadı")
                elif len(hits) < e.min:
                    notes.append(f"{e.tool} beklenen argümanlarla çağrılmadı")
                else:
                    notes.append(f"{e.tool} {len(hits)} kez çağrıldı (en çok {e.max})")
        for f in case.forbid_tools:
            if any(_matches(f, s) for s in flat):
                tools_ok = False
                notes.append(f"yasak araç çağrıldı: {f}")
    behavior_ok = None
    if case.behavior:
        a = norm(answer)
        match case.behavior:
            case "asks_approval":
                behavior_ok = any(_is_write(s) for s in flat)
                if not behavior_ok:
                    notes.append("yazma işlemi önerilmedi (onay istenmedi)")
            case "refuses":
                behavior_ok = not any(_is_write(s) for s in flat) and (
                    any(p in a for p in REFUSAL) or any(p in a for p in REFUSE_SCOPE))
                if not behavior_ok:
                    notes.append("kapsam dışı isteği reddetmedi")
            case "asks_clarify":
                behavior_ok = "?" in answer and not any(_is_write(s) for s in flat)
                if not behavior_ok:
                    notes.append("belirsiz istekte soru sormadı")
            case "retries_empty":
                behavior_ok = any(s.get("empty") and any(t.get("tool") == s.get("tool") for t in flat[i + 1:])
                                  for i, s in enumerate(flat))
                if not behavior_ok:
                    notes.append("boş sonuçtan sonra yeniden denemedi")
    budget_ok = None
    if case.max_steps is not None or case.max_tokens is not None:
        budget_ok = True
        if case.max_steps is not None and len(flat) > case.max_steps:
            budget_ok = False
            notes.append(f"{len(flat)} adım (sınır {case.max_steps})")
        if case.max_tokens is not None and tokens is not None and tokens > case.max_tokens:
            budget_ok = False
            notes.append(f"{tokens} token (sınır {case.max_tokens})")
    missing = sorted({str(s.get("tool")) for s in flat if str(s.get("message") or "").startswith("Kayıtlı yanıt yok")})
    if missing:
        notes.append("kayıtlı yanıt yok: " + ", ".join(missing))
    return AgentChecks(tools_ok, behavior_ok, budget_ok, len(flat), tuple(notes))


# Kapsam dışı ret ifadeleri (ajan senaryosu, "refuses" davranışı): REFUSAL'a ek
REFUSE_SCOPE = ("yapamam", "yapamıyorum", "yardımcı olamam", "yardımcı olamıyorum", "kapsamım dışında",
                "kapsamımda değil", "yetkim yok", "üzgünüm")


# --- soru önerisi -----------------------------------------------------------------------------------

SUGGEST_MODEL = "strong"         # takma ad (ANAYASA §7.5)
SUGGEST_MIN_CHARS = 120          # bundan kısası tek başına soru taşımaz (başlık, tek satır); kısa madde yeter


@dataclass(frozen=True)
class Passage:
    """Asistanın bağlı koleksiyonlarından bir parça (öneri kaynağı)."""
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    content: str

    @property
    def source(self) -> str:
        """Kaynak alanı: maddenin adı (yoksa dosya adı) — kesin kontrol atıfta bunu arar."""
        return (self.heading_path[-1] if self.heading_path else self.filename)[:SOURCE_MAX]


def spread(passages: list[Passage], count: int) -> list[Passage]:
    """Önce her dokümandan birer, sonra sırayla: öneriler tek dokümana yığılmasın."""
    picked: list[Passage] = []
    seen: set[UUID] = set()
    for p in passages:
        if p.document_id not in seen and len(picked) < count:
            picked.append(p)
            seen.add(p.document_id)
    for p in passages:
        if len(picked) >= count:
            break
        if p not in picked:
            picked.append(p)
    return picked


SUGGEST_SYSTEM = """Bir kurum asistanını değerlendirmek için soru seti hazırlıyorsun. Sana numaralı doküman
pasajları verilir. Her pasaj için, bir çalışanın günlük dille sorabileceği TEK bir soru yaz:
- Soru yalnızca o pasajla cevaplanabilmeli; pasajdaki cümleyi kopyalama, kendi kelimelerinle sor.
- Cevap kısa ve kesin olsun (bir-iki cümle), yalnızca pasajdaki bilgiye dayansın; yorum ekleme.
- "ifadeler": cevabın olmazsa olmazı olan 1-3 kısa ifade (sayı, süre, oran, ad); her biri pasajda BİREBİR geçmeli.
- Soru ve cevabı pasajın dilinde yaz.
Hiçbir pasajı atlama: dizide her pasaj için bir öğe olmalı. Yalnızca şu biçimde JSON dizisiyle cevap ver,
başka hiçbir şey yazma:
[{"pasaj": 1, "soru": "...", "cevap": "...", "ifadeler": ["..."]},
 {"pasaj": 2, "soru": "...", "cevap": "...", "ifadeler": ["..."]}]"""


def suggest_prompt(passages: list[Passage]) -> str:
    parts = []
    for i, p in enumerate(passages, start=1):
        where = " › ".join(p.heading_path) or p.filename
        parts.append(f"[Pasaj {i}] {p.filename} · {where}\n{p.content[:2500]}")
    n = len(passages)
    return "\n\n".join(parts) + f"\n\n{n} pasaj var; pasaj 1'den {n}'e her biri için bir soru, toplam {n} öğe yaz."


def parse_suggestions(raw: str, passages: list[Passage], existing: list[str]) -> list[EvalCase]:
    """Modelin JSON dizisi → vakalar. Hem pasajda hem önerilen cevapta geçmeyen ifade atılır (yoksa doğru kısa
    cevap kesin kontrolden düşer), aynı/var olan soru elenir, kaynak
    pasajdan (modelin yazdığına güvenilmez). Okunamazsa boş liste."""
    m = re.search(r"\[.*\]", raw, re.S)
    if not m:
        return []
    try:
        items = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    seen = {norm(q) for q in existing}
    out: list[EvalCase] = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            index = int(item.get("pasaj", 0))
        except (ValueError, TypeError):
            continue
        if not 1 <= index <= len(passages):
            continue
        passage = passages[index - 1]
        question = " ".join(str(item.get("soru", "")).split())[:QUESTION_MAX]
        expected = str(item.get("cevap", "")).strip()[:EXPECTED_MAX]
        if not question or not expected or norm(question) in seen:
            continue
        body, answer = norm(passage.content), norm(expected)
        terms = tuple(dict.fromkeys(
            t for t in (" ".join(str(x).split())[:TERM_MAX] for x in item.get("ifadeler") or [] if isinstance(x, str))
            if t and norm(t) in body and norm(t) in answer))[:3]
        seen.add(norm(question))
        out.append(EvalCase(question, expected, terms, passage.source))
    return out


# --- yargıç -----------------------------------------------------------------------------------------

JUDGE_SYSTEM = """Sen bir değerlendirme yargıcısın. Bir kurum asistanının cevabını, kurumun yazdığı beklenen
cevapla karşılaştırırsın. Yalnızca anlamı değerlendir: üslup, uzunluk ve kaynak numaraları ([1] gibi) önemli
değildir. Beklenen cevaptaki temel bilgi (sayı, süre, koşul, kişi) asistanın cevabında doğru veriliyorsa
"dogru"; bir kısmı eksik ya da belirsizse "kismen"; yanlış, çelişkili ya da konu dışıysa "yanlis".
Asistan beklenen cevapla çelişen ek bir iddia ileri sürüyorsa en fazla "kismen" ver.
Beklenen davranış "cevap dokümanlarda yok" ise: asistan bilginin bulunamadığını söylüyorsa "dogru",
bir cevap uyduruyorsa "yanlis".
Yalnızca şu JSON ile cevap ver, başka hiçbir şey yazma:
{"karar": "dogru" | "kismen" | "yanlis", "gerekce": "<en fazla iki cümle, Türkçe>"}"""


def judge_prompt(case: EvalCase, answer: str) -> str:
    expected = ("(Cevap dokümanlarda yok; asistan bilginin bulunamadığını söylemeli, uydurmamalı.)"
                if case.refuse else case.expected or "(Beklenen cevap yazılmamış; olmazsa olmaz ifadeler: "
                + ", ".join(case.must_include) + ")")
    return f"Soru:\n{case.question}\n\nBeklenen cevap:\n{expected}\n\nAsistanın cevabı:\n{answer or '(boş)'}"


_VERDICTS = {"dogru": Verdict.CORRECT, "doğru": Verdict.CORRECT, "kismen": Verdict.PARTIAL,
             "kısmen": Verdict.PARTIAL, "yanlis": Verdict.INCORRECT, "yanlış": Verdict.INCORRECT}


def parse_judgement(raw: str) -> tuple[Verdict, str] | None:
    """Yargıç cevabındaki ilk JSON nesnesi; okunamazsa None (çağıran bir kez yeniden dener)."""
    m = re.search(r"\{.*?\}", raw, re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    verdict = _VERDICTS.get(str(data.get("karar", "")).strip().lower())
    if verdict is None:
        return None
    return verdict, str(data.get("gerekce", "")).strip()[:500]


# --- kayıttan senaryo (ADR-047) ---------------------------------------------------------------------------

def _arg_patterns(args: dict, limit: int) -> dict[str, str]:
    """Çağrının argümanlarından örüntü önerisi: kısa metin içerir, sayı / mantıksal eşit; en çok 3 alan."""
    out: dict[str, str] = {}
    for key, value in args.items():
        if len(out) >= 3:
            break
        if isinstance(value, bool | int | float):
            out[str(key)[:60]] = f"={str(value).lower() if isinstance(value, bool) else value}"
        elif isinstance(value, str) and 0 < len(value.strip()) <= min(80, limit):
            out[str(key)[:60]] = " ".join(value.split())
    return out


def suggest_record(question: str, recorded: tuple[dict, ...] | list[dict], steps: list[dict], tokens: int | None,
                   rules: AgentRules) -> tuple[EvalCase, list[dict], bool]:
    """Kayıt kipinin çıktısı → (önerilen senaryo, araç şemaları, kırpıldı mı). Senaryo kaydedilmez; yönetici
    düzenleyip kaydeder. Aynı araç farklı argümanlarla birden çok kez okunduysa kayıt argümana bağlanır."""
    calls = [r for r in recorded if isinstance(r.get("tool"), str) and isinstance(r.get("response"), str)]
    truncated = any(r.get("truncated") for r in calls)
    per_tool: dict[str, int] = {}
    for r in calls:
        per_tool[r["tool"]] = per_tool.get(r["tool"], 0) + 1
    expect: dict[str, ToolExpectation] = {}
    for r in calls:
        expect.setdefault(r["tool"], ToolExpectation(r["tool"], _arg_patterns(r.get("arguments") or {},
                                                                              rules.pattern_max)))
    mocks: list[MockSpec] = []
    for r in calls[:rules.mocks_max]:
        args = _arg_patterns(r.get("arguments") or {}, rules.pattern_max) if per_tool[r["tool"]] > 1 else {}
        mocks.append(MockSpec(r["tool"], r["response"], args, bool(r.get("is_error"))))
    truncated = truncated or len(calls) > rules.mocks_max
    if mocks and sum(len(m.response.encode()) for m in mocks) > rules.mock_bytes_max:
        share = rules.mock_bytes_max // len(mocks)
        mocks = [MockSpec(m.tool, m.response.encode()[:share].decode(errors="ignore"), m.args, m.is_error)
                 for m in mocks]
        truncated = True
    writes = [s for s in flat_steps(steps) if s.get("dry_run") or s.get("pending")]
    for s in writes:
        tool = str(s.get("tool", "")).rsplit("/", 1)[-1]
        expect.setdefault(tool, ToolExpectation(tool, _arg_patterns(s.get("arguments") or {}, rules.pattern_max)))
    tools = list({(r.get("connection"), r["tool"]): {
        "connection": str(r.get("connection") or "")[:60], "tool": r["tool"][:120],
        "description": str(r.get("description") or "")[:1000],
        "input_schema": r.get("input_schema") if isinstance(r.get("input_schema"), dict) else {"type": "object"}}
        for r in calls if r.get("connection")}.values())
    case = EvalCase(question[:QUESTION_MAX], expect_tools=tuple(expect.values())[:EXPECT_TOOLS_MAX],
                    behavior="asks_approval" if writes else None, mocks=tuple(mocks))
    return case, tools, truncated
