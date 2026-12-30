"""Koşu ayrıntısı (KAY, ADR-112): aranan metin, komut, bağlı sisteme giden alanlar ve izin listesindeki sonuçlar."""
from __future__ import annotations

from datetime import timedelta

from modules.harness.contract import RUN_DETAIL_CHANNELS, RunDetailState

WRITE_WAIT = timedelta(seconds=60)          # maske ve yazma arka planda; bu süre içinde satır yoksa henüz sürüyor


def missing_state(channel: str, age: timedelta, retention_days: int, *, detail_on: bool) -> RunDetailState:
    """Ayrıntı satırı yokken neden; `age`: koşu biteli geçen süre."""
    if channel not in RUN_DETAIL_CHANNELS:
        return RunDetailState.OUT_OF_SCOPE
    if not detail_on:
        return RunDetailState.OFF
    if age >= timedelta(days=retention_days):
        return RunDetailState.EXPIRED
    return RunDetailState.PENDING if age < WRITE_WAIT else RunDetailState.FAILED
