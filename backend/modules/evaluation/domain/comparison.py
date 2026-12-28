"""İki koşunun soru başına karşılaştırılması (IAK, ADR-024 eki 1): saf kural.

Soru metniyle eşleşir; kimlik ve etiket dışında kaydı değişen soru girmez. İki koldan yalnızca aynı sıra numaralı,
ikisinde de cevap alınan denemeler alınır. Soru başına değerler iki yönlü kesin işaret testiyle karşılaştırılır.
Eşikler yöntemin parçasıdır, kurum ayarı değildir.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from math import comb
from statistics import mean, median

from modules.evaluation.contract import (
    CaseResult,
    Comparison,
    Criterion,
    CriterionResult,
    Decision,
    EvalCase,
    ExcludedQuestions,
    PassCount,
    QuestionComparison,
    UndecidedReason,
    Verdict,
)
from modules.evaluation.domain.cases import norm

ALPHA = Fraction(5, 100)
MIN_CHANGE = Fraction(5, 100)             # süre ve token: soru başına yeni / eski oranının ortancası
MAX_DROPPED = Fraction(10, 100)           # düşen deneme çifti payı bunu aşarsa ölçütte karar yok
MIN_QUESTIONS = 6                         # 6'ya 0'da p = 0,031; 5'e 0'da 0,063

type Pair = tuple[CaseResult, CaseResult]
type Value = Callable[[EvalCase, CaseResult], Fraction | None]


@dataclass(frozen=True)
class Arm:
    cases: Sequence[EvalCase]             # koşunun kendi soru kopyası; sırası `CaseResult.position`
    results: Sequence[CaseResult]
    repeats: int


@dataclass(frozen=True)
class _Question:
    position: int
    case: EvalCase
    pairs: list[Pair]                     # iki kolda da cevap alınan denemeler
    unanswered: tuple[int, int]


def compare(base: Arm, other: Arm, *, same_settings: bool, side_by_side: bool) -> Comparison:
    repeats = min(base.repeats, other.repeats)
    old, new = ({norm(c.question): (i, c) for i, c in enumerate(arm.cases)} for arm in (base, other))
    old_results, new_results = ({(r.position, r.attempt): r for r in arm.results} for arm in (base, other))
    matched = [_question(new[key], old[key][0], old_results, new_results, repeats)
               for key in new if key in old and _record(new[key][1]) == _record(old[key][1])]
    timing = None if side_by_side else UndecidedReason.DIFFERENT_TIMES
    same = UndecidedReason.SAME_SETTINGS if same_settings else None
    criteria = [_criterion(Criterion.CHECKS, [q for q in matched if _has_checks(q.case)], repeats, same)]
    if any(q.case.judged for q in matched):
        criteria.append(_criterion(Criterion.OVERALL, matched, repeats, UndecidedReason.JUDGE_UNVERIFIED))
    criteria += [_criterion(Criterion.DURATION, matched, repeats, same or timing),
                 _criterion(Criterion.TOKENS, matched, repeats, same)]
    return Comparison(
        same_settings, side_by_side, repeats, base.repeats != other.repeats, MIN_QUESTIONS,
        sum(q.unanswered[0] for q in matched), sum(q.unanswered[1] for q in matched),
        ExcludedQuestions(len(old.keys() & new.keys()) - len(matched), len(old.keys() - new.keys()),
                          len(new.keys() - old.keys()), sum(not q.pairs for q in matched)),
        tuple(criteria),
        tuple(QuestionComparison(q.position, q.case.question,
                                 _passes(q, _checks_value) if _has_checks(q.case) else None,
                                 _passes(q, _overall_value)) for q in matched if q.pairs))


def sign_test(ups: int, downs: int) -> Fraction:
    """İki yönlü kesin işaret testinin p değeri; eşitler sayılmaz."""
    n = ups + downs
    return min(Fraction(1), Fraction(2 * sum(comb(n, i) for i in range(min(ups, downs) + 1)), 2 ** n))


def _record(case: EvalCase) -> EvalCase:
    return replace(case, id=None, tag=None)


def _question(new: tuple[int, EvalCase], old_position: int, old_results: dict[tuple[int, int], CaseResult],
              new_results: dict[tuple[int, int], CaseResult], repeats: int) -> _Question:
    position, case = new
    trials = [(_answer(old_results.get((old_position, i))), _answer(new_results.get((position, i))))
              for i in range(repeats)]
    return _Question(position, case, [(a, b) for a, b in trials if a and b],
                     (sum(a is None for a, _ in trials), sum(b is None for _, b in trials)))


def _answer(result: CaseResult | None) -> CaseResult | None:
    """Asistan cevap veremediyse None. Yargıç hatasında cevabın süresi yazılıdır, deneme sayılır."""
    if result and result.verdict is Verdict.ERROR and not result.answer and result.duration_ms is None:
        return None
    return result


def _has_checks(case: EvalCase) -> bool:
    return bool(case.must_include or case.source or case.refuse or case.agentic)


def _checks_value(case: EvalCase, r: CaseResult) -> Fraction:
    wanted = ((case.must_include, r.must_include_ok), (case.source, r.source_ok), (case.refuse, r.refuse_ok),
              (case.expect_tools or case.forbid_tools, r.tools_ok), (case.behavior, r.behavior_ok),
              (case.max_steps or case.max_tokens, r.budget_ok))
    return Fraction(all(ok for defined, ok in wanted if defined))


def _overall_value(_case: EvalCase, r: CaseResult) -> Fraction | None:
    return None if r.verdict is Verdict.ERROR else Fraction(r.passed)


def _duration_value(_case: EvalCase, r: CaseResult) -> Fraction | None:
    return Fraction(r.duration_ms) if r.duration_ms else None


def _tokens_value(_case: EvalCase, r: CaseResult) -> Fraction | None:
    return Fraction(r.tokens) if r.tokens else None


_VALUES: dict[Criterion, Value] = {Criterion.CHECKS: _checks_value, Criterion.OVERALL: _overall_value,
                                   Criterion.DURATION: _duration_value, Criterion.TOKENS: _tokens_value}


def _values(q: _Question, value: Value) -> list[tuple[Fraction, Fraction]]:
    """Ölçütün iki kolda da ölçüldüğü denemeler; biri eksikse yalnızca o çift, yalnızca bu ölçütten düşer."""
    measured = [(value(q.case, a), value(q.case, b)) for a, b in q.pairs]
    return [(a, b) for a, b in measured if a is not None and b is not None]


def _passes(q: _Question, value: Value) -> PassCount | None:
    kept = _values(q, value)
    return PassCount(int(sum(a for a, _ in kept)), int(sum(b for _, b in kept)), len(kept)) if kept else None


def _criterion(criterion: Criterion, scope: list[_Question], repeats: int,
               blocked: UndecidedReason | None) -> CriterionResult:
    cost = criterion in (Criterion.DURATION, Criterion.TOKENS)
    middle: Callable[[list[Fraction]], Fraction] = median if cost else mean
    kept = [v for q in scope if (v := _values(q, _VALUES[criterion]))]
    sides = [(middle([a for a, _ in v]), middle([b for _, b in v])) for v in kept]
    total = len(scope) * repeats
    if blocked is None and total - sum(map(len, kept)) > MAX_DROPPED * total:
        blocked = UndecidedReason.TOO_MANY_ERRORS
    if blocked is None and len(sides) < MIN_QUESTIONS:
        blocked = UndecidedReason.TOO_FEW_QUESTIONS
    old = middle([a for a, _ in sides]) if sides else None
    new = middle([b for _, b in sides]) if sides else None
    decision = Decision.NOT_DECIDED if blocked or old is None or new is None else _decide(sides, old, new, cost=cost)
    ups, downs = sum(b > a for a, b in sides), sum(a > b for a, b in sides)
    return CriterionResult(criterion, decision, blocked, len(sides), None if old is None else float(old),
                           None if new is None else float(new), downs, ups, len(sides) - ups - downs)


def _decide(sides: list[tuple[Fraction, Fraction]], old: Fraction, new: Fraction, *, cost: bool) -> Decision:
    ups, downs = sum(b > a for a, b in sides), sum(a > b for a, b in sides)
    if sign_test(ups, downs) >= ALPHA:
        return Decision.UNCLEAR
    if not (new > old if ups > downs else new < old):     # soru sayısı ile gösterilen değer çelişiyor
        return Decision.UNCLEAR
    if cost and abs(median([b / a for a, b in sides]) - 1) < MIN_CHANGE:
        return Decision.TOO_SMALL
    return Decision.BETTER if (ups > downs) != cost else Decision.WORSE
