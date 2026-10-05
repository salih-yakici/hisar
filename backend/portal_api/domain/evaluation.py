"""Asistan değerlendirmesi (ADR-024): müşterinin altın seti, koşu, puanlama — saf kurallar.

Bir vaka: soru + beklenen cevap; isteğe bağlı olmazsa olmaz ifadeler, beklenen kaynak, "cevabı dokümanda
yok" işareti. Puan dört sinyalden: model yargıcı (doğru / kısmen / yanlış + gerekçe) ve üç kesin kontrol
(ifadeler geçiyor mu, beklenen kaynağa atıf var mı, kapsam dışında "bulunamadı" diyor mu).
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from hisar_core.errors import AppError

QUESTION_MAX = 2000
EXPECTED_MAX = 4000
TERM_MAX, TERMS_MAX = 100, 10
SOURCE_MAX = 200
TAG_MAX = 40
JUDGE_MODEL = "judge"            # takma ad (kural 3); LiteLLM yapılandırmasında eşlenir

# Kapsam dışı sorularda beklenen davranış: "bulunamadı" (agent-service sabit cevabı da bunu içerir)
REFUSAL = ("bulunamadı", "bulamadım", "bulunmamaktadır", "bulunmuyor", "yer almıyor", "yer almamaktadır",
           "düzenlenmemiş", "bilgi yok", "belirtilmemiş", "belirtilmemektedir", "bahsedilmemiş",
           "bahsedilmemektedir", "geçmiyor", "geçmemektedir", "içermiyor", "içermemektedir", "mevcut değil",
           "cevap veremiyorum", "yanıt veremiyorum")    # son ikisi: agent-service'in "koleksiyon yok" sabit cevabı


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
class EvalCase:
    question: str
    expected: str = ""
    must_include: tuple[str, ...] = ()
    source: str | None = None
    refuse: bool = False
    tag: str | None = None
    id: UUID | None = None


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


def clean_case(raw: EvalCase, row: int) -> EvalCase:
    question = _text(raw.question, QUESTION_MAX, "soru", row)
    if not question:
        raise AppError("validation_error", 422, f"{row}. satır: soru boş olamaz")
    expected = _text(raw.expected, EXPECTED_MAX, "beklenen cevap", row, multiline=True)
    terms = tuple(dict.fromkeys(t for t in (_text(t, TERM_MAX, "ifade", row) for t in raw.must_include) if t))
    if len(terms) > TERMS_MAX:
        raise AppError("validation_error", 422, f"{row}. satır: en fazla {TERMS_MAX} olmazsa olmaz ifade")
    if not raw.refuse and not expected and not terms:
        raise AppError("validation_error", 422,
                       f"{row}. satır: beklenen cevap ya da olmazsa olmaz ifade gerekli (ya da 'cevabı yok' işaretle)")
    source = _text(raw.source, SOURCE_MAX, "kaynak", row) or None
    tag = _text(raw.tag, TAG_MAX, "etiket", row) or None
    return EvalCase(question, expected, terms, source, raw.refuse, tag, raw.id)


def clean_cases(raw: list[EvalCase], limit: int, first_row: int = 1) -> list[EvalCase]:
    """first_row: hata iletisindeki satır numarası (dosyada başlık satırı varsa 2)."""
    if len(raw) > limit:
        raise AppError("eval_case_limit_reached", 422, f"Bir asistan için en fazla {limit} soru")
    cases = [clean_case(c, i) for i, c in enumerate(raw, start=first_row)]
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


def passed(verdict: Verdict, c: Checks, refuse: bool) -> bool:
    if refuse:
        return c.refuse_ok is True and verdict is not Verdict.INCORRECT
    return verdict is Verdict.CORRECT and c.must_include_ok is not False and c.source_ok is not False


# --- soru önerisi -----------------------------------------------------------------------------------

SUGGEST_MODEL = "strong"         # takma ad (kural 3)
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
