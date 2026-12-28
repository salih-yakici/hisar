"""Yan yana koşunun süre ve token tahmini (IAK Aşama 2): asistanın son biten koşularından, saf kural."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

ARMS = 2
RECENT_JOBS = 5                           # kaç koşuya bakılır (yan yana koşunun iki kolu tek koşu sayılır)


@dataclass(frozen=True)
class JobCost:
    """Biten bir koşunun ölçüleri."""
    wall_ms: int                          # baştan sona; yargıcın süresi dahil
    answers: int
    mean_tokens: float | None             # cevap başına ortalama; hiçbir cevapta token yazılı değilse None


def estimate_costs(jobs: Sequence[JobCost], questions: int, repeats: int) -> tuple[int | None, int | None]:
    """(süre ms, token); geçmişte ölçü yoksa None. Koşu içinde ortalama alınır (toplam, uzun cevapları da taşır),
    koşular arasında ortanca (tek sapan koşu tahmini bozmaz). Yargıcın tokeni kaydedilmiyor, tahminde yok."""
    answers = questions * repeats * ARMS
    durations = [j.wall_ms / j.answers for j in jobs if j.wall_ms and j.answers]
    tokens = [j.mean_tokens for j in jobs if j.mean_tokens is not None]
    return (round(median(durations) * answers) if durations else None,
            round(median(tokens) * answers) if tokens else None)
