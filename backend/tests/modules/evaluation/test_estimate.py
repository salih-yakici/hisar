"""Yan yana koşunun tahmini (IAK Aşama 2): saf kural."""
from modules.evaluation.domain.estimate import JobCost, estimate_costs


def test_mixed_set_estimates_the_real_total():
    """Üçte ikisi kısa, üçte biri uzun cevap: cevapların ortancası (200 token, 1 sn) toplamın üçte birini gösterirdi."""
    tokens, seconds = [200] * 20 + [1600] * 10, [1] * 20 + [8] * 10
    job = JobCost(sum(seconds) * 1000, 30, sum(tokens) / 30)
    assert estimate_costs([job] * 3, questions=15, repeats=1) == (100_000, 20_000)       # koşunun gerçek toplamı


def test_one_unusual_job_does_not_move_the_estimate():
    jobs = [JobCost(4000, 4, 100.0), JobCost(4400, 4, 110.0), JobCost(400_000, 4, 9000.0)]
    assert estimate_costs(jobs, questions=10, repeats=2) == (1100 * 40, 110 * 40)


def test_estimate_without_history_or_measures_is_unknown():
    assert estimate_costs([], 5, 1) == (None, None)
    assert estimate_costs([JobCost(0, 0, None)], 5, 1) == (None, None)
    assert estimate_costs([JobCost(900, 2, None)], 5, 1) == (4500, None)
