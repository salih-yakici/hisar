"""Değerlendirme seti (ADR-024, ADR-047): biçim, sınırlar, örüntü güvenliği — saf kurallar.

Bir vaka: soru + beklenen cevap; isteğe bağlı olmazsa olmaz ifadeler, beklenen kaynak, "cevabı dokümanda yok" işareti.
Ajan senaryosu: beklenen / yasak araçlar (örüntülü argümanlarla), beklenen davranış, adım / token sınırı, soru başına
kayıtlı bağlı sistem yanıtları.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from hisar_core.errors import AppError
from modules.evaluation.contract import BEHAVIORS, EvalCase, MockSpec, ToolExpectation, pattern_check

QUESTION_MAX = 2000
EXPECTED_MAX = 4000
TERM_MAX, TERMS_MAX = 100, 10
SOURCE_MAX = 200
TAG_MAX = 40
MAX_STEPS_LIMIT = 50
EXPECT_TOOLS_MAX = 10
TOOL_NAME_MAX = 160
ARGS_PER_TOOL_MAX = 8


@dataclass(frozen=True)
class AgentRules:
    """Kurumun kısıtları (docs/11): kayıtlı yanıt sayısı ve toplam boyutu, örüntü uzunluğu."""
    mocks_max: int = 10
    mock_bytes_max: int = 65_536
    pattern_max: int = 200


def _text(value: object, limit: int, what: str, row: int, multiline: bool = False) -> str:  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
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
            out[name] = pattern_check(str(value), rules.pattern_max)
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


def norm(text: str) -> str:
    text = text.replace("İ", "i").replace("I", "ı").lower()
    text = re.sub(r"(?<=\d)[.](?=\d{3}\b)", "", text)          # 360.000 → 360000 (1,5 korunur)
    return re.sub(r"\s+", " ", text).strip()
