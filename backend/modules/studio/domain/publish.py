"""Asistan yayını (ADR-043): kurumun yayın kuralları ve kural motoru (saf). Kayıt tipleri sözleşmede.

Platform yayına kapı koymaz; kurum isterse kural tanımlar. Kural = tür + parametre; yeni tür eklemek `check`'e bir
dal ekler, çağıranları değiştirmez. Sonraki türler (dört göz, onaylı yazmada ek onay) "yayın isteği" akışıyla gelir.
"""
from __future__ import annotations

from collections.abc import Mapping

from hisar_core.errors import AppError
from modules.evaluation.contract import LastEval
from modules.platform.contract import ChangeRequest
from modules.studio.contract import PublishRules, RuleResult, Skill, SkillUpdate, from_snapshot

NOTE_MAX = 500
SCORE_MAX = 100             # değerlendirme skoru yüzde


def skill_updates(selected: tuple[str, ...], available: Mapping[str, Skill],
                  published: Mapping[str, object] | None) -> list[SkillUpdate]:
    """Asistan tanımı aynı kalsa da seçili skill'in içeriği yayındakinden farklıysa yeni yayın gerekir."""
    out: list[SkillUpdate] = []
    for slug in selected:
        skill = available.get(slug)
        if skill is None:
            continue
        entry = from_snapshot(slug, published[slug]) if published and slug in published else None
        if entry is None:
            if published is not None:               # göçle gelen v1 (None) canlı katalogla çalışır: fark yok
                out.append(SkillUpdate(slug, skill.name, None, skill.version))
        else:
            # H3 anlık görüntüsü yalnızca yönerge metniydi: onu karşılaştır; yenisinde içeriğin tamamı
            assert published is not None
            changed = entry.instruction != skill.instruction if isinstance(published[slug], str) else \
                entry.content_hash() != skill.content_hash()
            if changed:
                out.append(SkillUpdate(slug, skill.name, entry.version, skill.version))
    return out


    # Dört göz bayrakları platformun onay sözleşmesinde (`ApprovalRules`, HS)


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


def clean_rules(min_eval_score: int | None, require_eval: bool) -> tuple[int | None, bool]:  # noqa: FBT001 DZ2 taban (ADR-094)
    if min_eval_score is not None and not 0 <= min_eval_score <= SCORE_MAX:
        raise AppError("validation_error", 422, "Asgari skor 0–100 arası olmalı")
    return min_eval_score, bool(require_eval)


def require_rules(results: list[RuleResult]) -> None:
    failed = [r for r in results if not r.ok]
    if failed:
        raise AppError("publish_rule_failed", 409, " ".join(r.detail for r in failed),
                       [{"field": r.rule, "issue": "failed"} for r in failed])


def require_fresh(request: ChangeRequest, fingerprint: str) -> None:
    """Onaylanan istek, istek anındaki hedefe uygulanır; hedef değiştiyse geçersiz (yeniden istenmeli)."""
    if request.fingerprint != fingerprint:
        raise AppError("change_request_stale", 409, "Hedef istekten sonra değişti; isteği yeniden gönder")
