"""Şablon kuralları (docs/07, SK): ham şablon sözlüğü → doğrulanmış `Template`. Dosya şablonları (`catalog_files`) ve
operatörün yayımladığı şablonlar (ADR-080) aynı kurallardan geçer. Saf; IO yok."""
from __future__ import annotations

from typing import Any

from hisar_core.errors import AppError
from hisar_core.json_values import is_array, is_object
from modules.studio.contract import (
    CONTEXT_KEEP_PCT_RANGE,
    GUARD_CHOICE_FIELDS,
    PLAN_MODES,
    SLUG_PATTERN,
    Definition,
    Evaluation,
    HowItWorksStep,
    RetrievalMode,
    Template,
    carries_reasoning,
    carries_write_connections,
    stored_retrieval,
)

VERIFIED_MIN_CASES = 40      # docs/07: değerlendirme seti en az 40 senaryo olmadan şablon doğrulanmış sayılmaz
_RETRIEVAL_MODES = tuple(m.value for m in RetrievalMode)
HOW_IT_WORKS_MAX = 8         # SGT Y2: kartın "Nasıl çalışır" satır sınırı
STEP_TEXT_MAX, STEP_NOTE_MAX, DATA_NOTE_MAX = 120, 200, 300     # SGT Y2: kart metni uzunlukları (karakter)


def _check_plan(raw: dict[str, Any]) -> None:
    """Aynı nedenle: plan modu ve iş akışı satırı (PY) sessizce kapalıya / atlanmaya düşmesin."""
    if "plan_mode" in raw and raw["plan_mode"] not in PLAN_MODES:
        raise AppError("template_invalid", 422, f"plan_mode: {', '.join(PLAN_MODES)}")
    rows: object = raw.get("workflow", [])
    if not is_array(rows) or not all(
            is_object(x) and isinstance(x.get("text"), str) and isinstance(x.get("required", False), bool)
            and set(x) <= {"text", "required"} for x in rows):
        raise AppError("template_invalid", 422, "workflow: {text, required} satırlarının listesi")


def _step(row: object) -> HowItWorksStep | None:
    """Biçime uymayan satır None (çağıran reddeder); `optional` gerçek bool, metin kırpılmaz."""
    if not is_object(row) or not set(row) <= {"text", "note", "optional"}:
        return None
    text, note, optional = row.get("text"), row.get("note", ""), row.get("optional", False)
    if not isinstance(text, str) or not isinstance(note, str) or type(optional) is not bool:
        return None
    text, note = text.strip(), note.strip()
    if not text or len(text) > STEP_TEXT_MAX or len(note) > STEP_NOTE_MAX:
        return None
    return HowItWorksStep(text, note, optional)


def _card(raw: dict[str, Any]) -> tuple[bool, tuple[HowItWorksStep, ...], str]:
    """Kart alanları (SGT Y1, Y2): `listed`, `how_it_works`, `data_note`. Tanıma ve talimata girmez; biçim dışı değer
    sessizce varsayılana düşmez ya da kırpılmaz (`_check_plan` deseni)."""
    listed = raw.get("listed", True)
    if type(listed) is not bool:
        raise AppError("template_invalid", 422, "listed: true ya da false")
    rows: object = raw.get("how_it_works", [])
    steps = [_step(x) for x in rows] if is_array(rows) and len(rows) <= HOW_IT_WORKS_MAX else [None]
    if None in steps:
        raise AppError("template_invalid", 422,
                       f"how_it_works: en çok {HOW_IT_WORKS_MAX} satır; text (≤ {STEP_TEXT_MAX}), isteğe bağlı note "
                       f"(≤ {STEP_NOTE_MAX}) ve optional (true / false)")
    note: object = raw.get("data_note", "")
    if not isinstance(note, str) or len(note.strip()) > DATA_NOTE_MAX:
        raise AppError("template_invalid", 422, f"data_note: en çok {DATA_NOTE_MAX} karakterlik metin")
    return listed, tuple(s for s in steps if s is not None), note.strip()


def _check_tenant_choices(raw: dict[str, Any]) -> None:
    """Kurumun asistanında seçilen alanlar şablonda taşınmaz: gelişmiş model ayarı (MAY) ve düşünme seviyesi (RE)
    modele bağlı; koruma seçimi (KS, KYR) ve sistem başına yazma izni (ARC) kurumun."""
    if "sampling" in raw:
        raise AppError("template_invalid", 422, "sampling şablonda taşınmaz (asistanın Gelişmiş bölümünde ayarlanır)")
    if carries_reasoning(raw):
        raise AppError("template_invalid", 422,
                       "reasoning_effort şablonda taşınmaz (asistanın Davranış adımında seçilir)")
    if carries_write_connections(raw):
        raise AppError("template_invalid", 422,
                       "mcp_write_connections şablonda taşınmaz (yazma izni asistanda, sistem başına seçilir)")
    if any(raw.get(k) is not None for k in GUARD_CHOICE_FIELDS):
        raise AppError("template_invalid", 422,
                       f"{' / '.join(GUARD_CHOICE_FIELDS)} şablonda taşınmaz (asistanda seçilir)")


def parse_template(raw: dict[str, Any], *, max_tools: int, known_skills: frozenset[str] | set[str]) -> Template:
    """Kural dışı → AppError(template_invalid, 422); yükleyici dosya adıyla, konsol olduğu gibi gösterir."""
    slug = str(raw.get("slug", ""))
    if not SLUG_PATTERN.match(slug):
        raise AppError("template_invalid", 422, "slug biçime uygun olmalı (küçük harf, rakam, tire; 3–50 karakter)")
    # Şablonda yanlış yazılmış kip sessizce varsayılana dönmesin (`from_dict` bunu yalnızca saklı veri için yapar)
    if "retrieval_mode" in raw and stored_retrieval(raw["retrieval_mode"]) not in _RETRIEVAL_MODES:
        raise AppError("template_invalid", 422, f"retrieval_mode: {', '.join(_RETRIEVAL_MODES)}")
    _check_plan(raw)
    # Aynı nedenle: tamsayı olmayan kalan kısım (ör. "40%") sessizce kurum ayarına düşmesin; aralık `validated`'da
    if "context_keep_pct" in raw and type(raw["context_keep_pct"]) is not int:
        low, high = CONTEXT_KEEP_PCT_RANGE
        raise AppError("template_invalid", 422, f"context_keep_pct: {low}–{high} arası tamsayı")
    _check_tenant_choices(raw)
    listed, how_it_works, data_note = _card(raw)
    try:
        definition = Definition.from_dict(raw).validated(max_tools, known_skills)
    except AppError as exc:
        raise AppError("template_invalid", 422, exc.message) from None
    name, description = str(raw.get("name", "")).strip(), str(raw.get("description", "")).strip()
    if not name or not description:
        raise AppError("template_invalid", 422, "name ve description zorunlu")
    evaluation = None
    if raw.get("evaluation"):
        e = raw["evaluation"]
        try:
            evaluation = Evaluation(int(e["passed"]), int(e["total"]), str(e["date"]), str(e["report"]))
        except (KeyError, TypeError, ValueError):
            raise AppError("template_invalid", 422, "evaluation: passed, total, date, report gerekli") from None
    if raw.get("verified") and (evaluation is None or evaluation.total < VERIFIED_MIN_CASES):
        raise AppError("template_invalid", 422,
                       f"verified için en az {VERIFIED_MIN_CASES} senaryoluk evaluation gerekli")
    try:
        version = int(raw.get("version", 1))
    except (TypeError, ValueError):
        raise AppError("template_invalid", 422, "version tam sayı olmalı") from None
    return Template(
        slug=slug, version=version, name=name, description=description, definition=definition,
        document_types=tuple(map(str, raw.get("document_types") or ())),
        example_questions=tuple(map(str, raw.get("example_questions") or ())),
        verified=bool(raw.get("verified", False)), evaluation=evaluation,
        category=str(raw.get("category") or "Genel").strip()[:40] or "Genel",
        task_prompt=str(raw.get("task_prompt") or "").strip()[:4000],
        listed=listed, how_it_works=how_it_works, data_note=data_note,
    )
