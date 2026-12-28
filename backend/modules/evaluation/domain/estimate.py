"""Yan yana koşunun süre ve token tahmini (IAK Aşama 2): asistanın son biten koşularından, saf kural."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

ARMS = 2
RECENT_JOBS = 5                           # kaç koşuya bakılır (yan yana koşunun iki kolu tek koşu sayılır)


@dataclass(frozen=True)
class JobCost:
    """Biten bir koşunun ölçüleri: baştan sona süresi ve cevap başına değerler."""
    wall_ms: int
    answers: int
    durations: Sequence[int]
    tokens: Sequence[int]


def estimate_costs(jobs: Sequence[JobCost], questions: int, repeats: int) -> tuple[int | None, int | None]:
    """(süre ms, token); geçmişte ölçü yoksa None. Yargıcın süresi koşunun toplamından gelir: cevap süreleri çıkınca
    kalan. Yargıcın tokeni kaydedilmiyor, tahminde yok."""
    answers = questions * repeats * ARMS
    durations = [d for j in jobs for d in j.durations]
    tokens = [t for j in jobs for t in j.tokens]
    rest = [max(0, j.wall_ms - sum(j.durations)) / j.answers for j in jobs if j.answers]
    return (round((median(durations) + median(rest)) * answers) if durations else None,
            round(median(tokens) * answers) if tokens else None)
