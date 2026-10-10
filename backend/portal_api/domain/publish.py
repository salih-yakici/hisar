"""Asistan yayını (ADR-043): sürümler, kurumun yayın kuralları ve kural motoru (saf).

Platform yayına kapı koymaz; kurum isterse kural tanımlar. Kural = tür + parametre; yeni tür eklemek `check`'e bir
dal ekler, çağıranları değiştirmez. Sonraki türler (dört göz, onaylı yazmada ek onay) "yayın isteği" akışıyla gelir.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from hisar_core.assistants import Definition
from hisar_core.errors import AppError

NOTE_MAX = 500


@dataclass(frozen=True)
class AssistantVersion:
    version: int
    definition: Definition
    collection_ids: tuple[UUID, ...]
    fingerprint: str
    note: str
    published_by: str | None
    published_at: datetime


@dataclass(frozen=True)
class PublishRules:
    min_eval_score: int | None = None     # 0–100: son değerlendirme (bu taslakla) en az bu skor
    require_eval: bool = False            # son değişiklikten sonra en az bir değerlendirme
    changed_by: str | None = None
    changed_at: datetime | None = None


@dataclass(frozen=True)
class LastEval:
    score: int                            # 0–100
    fingerprint: str | None
    finished_at: datetime | None


@dataclass(frozen=True)
class RuleResult:
    rule: str                             # min_eval_score | require_eval
    ok: bool
    detail: str


def check(rules: PublishRules, draft_fingerprint: str, last: LastEval | None) -> list[RuleResult]:
    matches = last is not None and last.fingerprint == draft_fingerprint
    out: list[RuleResult] = []
    if rules.require_eval:
        out.append(RuleResult("require_eval", matches,
                              "Son değişiklikten sonra değerlendirme koştu." if matches else
                              "Son değişiklikten sonra değerlendirme koşulmadı."))
    if rules.min_eval_score is not None:
        ok = matches and last is not None and last.score >= rules.min_eval_score
        detail = (f"Son değerlendirme %{last.score}, eşik %{rules.min_eval_score}." if matches and last else
                  f"Bu taslakla değerlendirme yok (eşik %{rules.min_eval_score}).")
        out.append(RuleResult("min_eval_score", ok, detail))
    return out


def clean_note(raw: str | None) -> str:
    note = " ".join((raw or "").split())
    if not 1 <= len(note) <= NOTE_MAX:
        raise AppError("validation_error", 422, f"Sürüm notu 1–{NOTE_MAX} karakter olmalı")
    return note


def clean_rules(min_eval_score: int | None, require_eval: bool) -> tuple[int | None, bool]:
    if min_eval_score is not None and not 0 <= min_eval_score <= 100:
        raise AppError("validation_error", 422, "Asgari skor 0–100 arası olmalı")
    return min_eval_score, bool(require_eval)
