"""İki koşunun karşılaştırma kuralı (IAK, ADR-024 eki 1): eşleşme, eşit deneme, hata, işaret testi, eşikler."""
from __future__ import annotations

import random
from contextlib import asynccontextmanager
from dataclasses import replace
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from hisar_core.identity import Actor, Principal, Role
from modules.evaluation.contract import (
    CaseResult,
    Criterion,
    Decision,
    EvalAssistant,
    EvalCase,
    MockSpec,
    RunActor,
    RunStatus,
    UndecidedReason,
    Verdict,
)
from modules.evaluation.domain.comparison import Arm, compare, sign_test
from modules.evaluation.services.evaluation_service import EvaluationService
from tests.contracts.evaluation.fakes import EvalWorld, FakeEvalStore

CASE = EvalCase("Soru?", "Cevap", ("ifade",))


def _cases(n: int, case: EvalCase = CASE) -> list[EvalCase]:
    return [replace(case, question=f"Soru {i}?") for i in range(n)]


def _result(position: int, ok: bool = True, attempt: int = 0, *, ms: int | None = 1000,
            tokens: int | None = 1000) -> CaseResult:
    verdict = Verdict.CORRECT if ok else Verdict.INCORRECT
    return CaseResult(position, None, "", "", False, "cevap", verdict, "", ok, None, None, ok, duration_ms=ms,
                      tokens=tokens, attempt=attempt)


def _failed(position: int, attempt: int = 0) -> CaseResult:
    """Asistan cevap veremedi (`EvalRunner._error_result`)."""
    return CaseResult(position, None, "", "", False, "", Verdict.ERROR, "", None, None, None, False, attempt=attempt)


def _unjudged(position: int, attempt: int = 0) -> CaseResult:
    """Yargıç cevap veremedi: cevap ve kesin kontroller sağlam."""
    return replace(_result(position, attempt=attempt), verdict=Verdict.ERROR, passed=False)


def _arm(marks: list[str], case: EvalCase = CASE) -> Arm:
    """Soru başına deneme dizisi: `1` geçti, `0` kaldı, `x` asistan hatası, `j` yargıç hatası."""
    make = {"1": _result, "0": lambda i, attempt: _result(i, False, attempt), "x": _failed, "j": _unjudged}
    results = [make[m](i, attempt=a) for i, row in enumerate(marks) for a, m in enumerate(row)]
    return Arm(_cases(len(marks), case), results, len(marks[0]))


def _costs(values: list[int | None]) -> Arm:
    return Arm(_cases(len(values)), [_result(i, ms=v, tokens=v) for i, v in enumerate(values)], 1)


def _compare(base: Arm, other: Arm, *, same: bool = False, together: bool = False):
    c = compare(base, other, same_settings=same, side_by_side=together)
    return c, {r.criterion: r for r in c.criteria}


def test_sign_test_needs_six_one_sided_questions():
    assert [float(sign_test(n, 0)) for n in (5, 6)] == [0.0625, 0.03125]
    assert sign_test(0, 0) == 1 and sign_test(3, 5) == sign_test(5, 3) > 0.05
    assert sign_test(11, 1) < 0.05 and sign_test(8, 1) < 0.05


@pytest.mark.parametrize(("wins", "decision"), [(5, Decision.UNCLEAR), (6, Decision.BETTER)])
def test_five_and_six_differing_questions(wins, decision):
    base, other = _arm(["0"] * wins + ["1"] * 10), _arm(["1"] * (wins + 10))
    c, rows = _compare(base, other)
    checks = rows[Criterion.CHECKS]
    assert (checks.decision, checks.reason, checks.questions) == (decision, None, wins + 10)
    assert (checks.base_higher, checks.other_higher, checks.equal) == (0, wins, 10)
    assert (checks.base, checks.other) == (pytest.approx(10 / (wins + 10)), 1.0)
    assert (c.questions[0].checks.base, c.questions[0].checks.other, c.questions[0].checks.trials) == (0, 1, 1)
    _, back = _compare(other, base)
    assert back[Criterion.CHECKS].decision is (Decision.WORSE if wins == 6 else Decision.UNCLEAR)


def test_exactly_six_questions_are_enough():
    checks = _compare(_arm(["0"] * 6), _arm(["1"] * 6))[1][Criterion.CHECKS]
    assert (checks.questions, checks.decision, checks.reason) == (6, Decision.BETTER, None)


def test_same_behaviour_with_one_and_three_repeats_stays_under_five_percent():
    """Ortak deneme alınmasa 50 soruda yanlış karar %22–35 olurdu (docs/denetim/2026-12-28-iak.md §3, 1)."""
    rng, wrong, runs = random.Random(20261228), 0, 300
    for _ in range(runs):
        chance = [rng.uniform(0.6, 0.95) for _ in range(50)]
        base, other = (_arm(["".join("1" if rng.random() < p else "0" for _ in range(n)) for p in chance])
                       for n in (1, 3))
        c, rows = _compare(base, other)
        assert (c.repeats, c.repeats_differ) == (1, True)
        wrong += rows[Criterion.CHECKS].decision is not Decision.UNCLEAR
    assert wrong / runs <= 0.05


def test_judge_error_drops_only_the_judged_row():
    c, rows = _compare(_arm(["1"] * 10), _arm(["1"] * 9 + ["j"]))
    assert (rows[Criterion.CHECKS].questions, rows[Criterion.OVERALL].questions) == (10, 9)
    assert rows[Criterion.TOKENS].questions == rows[Criterion.DURATION].questions == 10
    assert (c.unanswered_base, c.unanswered_other, c.excluded.no_answer) == (0, 0, 0)
    assert c.questions[9].overall is None and c.questions[9].checks.trials == 1
    overall = rows[Criterion.OVERALL]
    assert (overall.decision, overall.reason) == (Decision.NOT_DECIDED, UndecidedReason.JUDGE_UNVERIFIED)


def test_one_failed_attempt_drops_only_that_pair():
    c, rows = _compare(_arm(["111"] * 10), _arm(["111"] * 8 + ["1x0", "xxx"]))
    assert (c.unanswered_base, c.unanswered_other, c.excluded.no_answer) == (0, 4, 1)
    assert (c.questions[8].checks.base, c.questions[8].checks.other, c.questions[8].checks.trials) == (2, 1, 2)
    assert len(c.questions) == rows[Criterion.CHECKS].questions == 9
    # 30 çiftin 4'ü düştü (%13): bu ölçütlerde karar yok; 3'ü düşseydi (%10) karar verilirdi
    assert rows[Criterion.CHECKS].reason is rows[Criterion.TOKENS].reason is UndecidedReason.TOO_MANY_ERRORS
    _, rows = _compare(_arm(["111"] * 10), _arm(["111"] * 9 + ["xxx"]))
    assert (rows[Criterion.CHECKS].decision, rows[Criterion.CHECKS].reason) == (Decision.UNCLEAR, None)


def test_direction_conflict_is_unclear():
    """18 soruda biraz iyi, 6 soruda çok kötü: soru sayısı yeniyi, gösterilen puan eskiyi haklı çıkarır."""
    base, other = _arm(["110"] * 18 + ["111"] * 6), _arm(["111"] * 18 + ["000"] * 6)
    checks = _compare(base, other)[1][Criterion.CHECKS]
    assert sign_test(checks.other_higher, checks.base_higher) < 0.05
    assert (checks.decision, checks.base, checks.other) == (Decision.UNCLEAR, 0.75, 0.75)


def test_same_settings_never_decides():
    c, rows = _compare(_arm(["0"] * 20), _arm(["1"] * 20), same=True, together=True)
    assert c.same_settings and {r.decision for r in rows.values()} == {Decision.NOT_DECIDED}
    assert {k: r.reason for k, r in rows.items()} == {
        Criterion.CHECKS: UndecidedReason.SAME_SETTINGS, Criterion.OVERALL: UndecidedReason.JUDGE_UNVERIFIED,
        Criterion.DURATION: UndecidedReason.SAME_SETTINGS, Criterion.TOKENS: UndecidedReason.SAME_SETTINGS}


def test_changed_added_and_removed_questions_are_excluded():
    base, other = _arm(["1"] * 10), _arm(["1"] * 10)
    cases = list(other.cases)
    cases[0] = replace(cases[0], mocks=(MockSpec("crm", "başka yanıt"),))
    cases[1] = replace(cases[1], expected="Başka")
    cases[2] = replace(cases[2], tag="etiket")                                    # etiket sayılmaz
    cases[3] = replace(cases[3], question="Yepyeni?")
    c, rows = _compare(base, replace(other, cases=cases))
    assert (c.excluded.changed, c.excluded.only_base, c.excluded.only_other, c.excluded.no_answer) == (2, 1, 1, 0)
    checks = rows[Criterion.CHECKS]
    assert (checks.questions, checks.reason) == (7, None)                         # değişmiş soru %10'a sayılmaz


def test_questions_match_when_the_set_was_reordered():
    base, other = _arm(["1", "0", "0"]), _arm(["1", "0", "0"])
    c, _ = _compare(base, replace(other, cases=[other.cases[2], other.cases[1], other.cases[0]]))
    assert [(q.position, q.question, q.checks.base, q.checks.other) for q in c.questions] == [
        (0, "Soru 2?", 0, 1), (1, "Soru 1?", 0, 0), (2, "Soru 0?", 1, 0)]


def test_large_set_with_few_checks_cannot_decide():
    plain = EvalCase("Soru?", "Cevap", mocks=(MockSpec("crm", "yanıt"),))          # kesin kontrol sayılmaz
    cases = [*_cases(40, plain)[:36], *_cases(40)[36:]]
    base, other = (Arm(cases, arm.results, 1) for arm in (_arm(["0"] * 40), _arm(["1"] * 40)))
    c, rows = _compare(base, other)
    checks = rows[Criterion.CHECKS]
    assert (checks.questions, checks.decision, checks.reason) == (
        4, Decision.NOT_DECIDED, UndecidedReason.TOO_FEW_QUESTIONS)
    assert c.min_questions == 6 and c.questions[0].checks is None and rows[Criterion.OVERALL].questions == 40


def test_checks_ignore_the_verdict_and_require_every_defined_check():
    case = EvalCase("Soru?", source="izin", behavior="refuses", max_steps=3)
    good = replace(_result(0, False), source_ok=True, behavior_ok=True, budget_ok=True)       # yargıç "yanlış" dedi
    bad = replace(good, budget_ok=False, passed=True, verdict=Verdict.CORRECT)
    c, rows = _compare(Arm(_cases(1, case), [good], 1), Arm(_cases(1, case), [bad], 1))
    assert (c.questions[0].checks.base, c.questions[0].checks.other) == (1, 0)
    assert Criterion.OVERALL not in rows                                          # yargıç kullanan soru yok


def test_empty_comparison_has_no_values():
    only = EvalCase("Soru?", "Cevap")
    c, rows = _compare(_arm(["x"], only), _arm(["1"], only))
    assert c.questions == () and (c.unanswered_base, c.excluded.no_answer) == (1, 1)
    checks = rows[Criterion.CHECKS]
    assert (checks.questions, checks.base, checks.reason) == (0, None, UndecidedReason.TOO_FEW_QUESTIONS)


@pytest.mark.parametrize(("factor", "decision"), [
    (1.04, Decision.TOO_SMALL), (0.96, Decision.TOO_SMALL), (1.06, Decision.WORSE), (0.94, Decision.BETTER)])
def test_small_but_steady_cost_change(factor, decision):
    base = [1000 + 100 * i for i in range(20)]
    rows = _compare(_costs(base), _costs([round(v * factor) for v in base]), together=True)[1]
    assert rows[Criterion.TOKENS].decision is rows[Criterion.DURATION].decision is decision


@pytest.mark.parametrize(("new", "decision"), [
    (950, Decision.BETTER),                  # tam %5: sınır karara dahil
    (1051, Decision.WORSE)])                 # yeni / eski %5,1; ters oran (eski / yeni) %4,9 olurdu
def test_minimum_change_is_measured_as_new_over_old(new, decision):
    rows = _compare(_costs([1000] * 20), _costs([new] * 20), together=True)[1]
    assert rows[Criterion.TOKENS].decision is rows[Criterion.DURATION].decision is decision


def test_minimum_change_counts_equal_questions():
    """13 soruda %50 artış, 14 soruda eşit: test karar verir ama eşitler dahil oranın ortancası 1'dir."""
    same = [10] * 7 + [5000] * 7
    base, other = _costs([*range(1000, 1013), *same]), _costs([*range(1500, 1513), *same])
    tokens = _compare(base, other)[1][Criterion.TOKENS]
    assert (tokens.other_higher, tokens.equal, tokens.base, tokens.other) == (13, 14, 1006, 1506)
    assert tokens.decision is Decision.TOO_SMALL


def test_missing_cost_drops_the_pair_from_that_criterion_only():
    values: list[int | None] = [1000] * 20
    base, other = _costs(values), _costs(values)
    results = [replace(other.results[0], tokens=None), *other.results[1:]]
    rows = _compare(base, replace(other, results=results))[1]
    assert (rows[Criterion.TOKENS].questions, rows[Criterion.DURATION].questions,
            rows[Criterion.CHECKS].questions) == (19, 20, 20)


def test_duration_is_decided_only_side_by_side():
    base, other = _costs([1000] * 20), _costs([2000] * 20)
    late = _compare(base, other)[1]
    assert (late[Criterion.DURATION].decision, late[Criterion.DURATION].reason) == (
        Decision.NOT_DECIDED, UndecidedReason.DIFFERENT_TIMES)
    assert (late[Criterion.DURATION].base, late[Criterion.DURATION].other) == (1000, 2000)
    assert late[Criterion.TOKENS].decision is Decision.WORSE
    assert _compare(base, other, together=True)[1][Criterion.DURATION].decision is Decision.WORSE


@pytest.mark.parametrize(("prints", "same"), [((None, None), False), (("iz", None), False), (("iz", "iz"), True)])
async def test_runs_without_fingerprint_are_not_the_same_settings(prints, same):
    """Parmak izi olmayan eski koşuların ayarı bilinmez: "aynı ayar" denmez, karar verilir."""
    tenant, assistant = uuid4(), uuid4()
    store = FakeEvalStore(EvalWorld(), tenant)
    runs = []
    for mark, print_ in zip(("0", "1"), prints, strict=True):
        arm = _arm([mark] * 6)
        run = await store.create_run(assistant, RunActor("kc-1", "owner", ()), arm.cases, None, print_)
        for result in arm.results:
            await store.add_result(run, result)
        await store.set_status(run, RunStatus.DONE)
        runs.append(run)

    async def get(_):
        return EvalAssistant(assistant, (), None, None, None)

    @asynccontextmanager
    async def scope(_):
        yield SimpleNamespace(evals=store, assistants=SimpleNamespace(get=get))
    unused: Any = None                                         # karşılaştırma dosya, model ve doküman kullanmaz
    service = EvaluationService(scope, unused, unused, unused, "portal-api")
    c = await service.compare(Principal(tenant, Actor.USER, "kc-1", Role.OWNER), assistant, *runs)
    checks = next(r for r in c.criteria if r.criterion is Criterion.CHECKS)
    assert (c.same_settings, checks.decision) == (same, Decision.NOT_DECIDED if same else Decision.BETTER)
