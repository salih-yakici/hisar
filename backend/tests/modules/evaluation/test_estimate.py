"""Yan yana koşunun tahmini (IAK Aşama 2): saf kural."""
from modules.evaluation.domain.estimate import JobCost, estimate_costs


def test_estimate_doubles_arms_and_adds_judge_time_from_wall_clock():
    # Cevap 1000 ms, koşu cevap başına 1500 ms sürmüş: kalan 500 ms yargıç
    jobs = [JobCost(6000, 4, [1000, 1000, 1000, 1000], [200, 300, 400])]
    assert estimate_costs(jobs, questions=10, repeats=2) == (1500 * 40, 300 * 40)


def test_estimate_without_history_or_measures_is_unknown():
    assert estimate_costs([], 5, 1) == (None, None)
    assert estimate_costs([JobCost(900, 2, [], [])], 5, 1) == (None, None)
    assert estimate_costs([JobCost(100, 1, [400], [])], 1, 1) == (800, None)      # saat kayması eksiye düşürmez
