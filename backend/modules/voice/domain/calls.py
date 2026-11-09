"""Sesli görüşme kaydı (SES S6, ADR-089): voice-agent'ın gönderdiği özetin doğrulanması. İçerik yok."""
from __future__ import annotations

import re
from dataclasses import dataclass

from hisar_core.errors import AppError

END_REASONS = ("client_left", "silence", "max_duration", "error")
_CODE = re.compile(r"[a-z0-9_:]{1,60}")


@dataclass(frozen=True)
class CallSummary:
    assistant: str
    duration_s: float
    turns: int
    stt: tuple[int | None, int | None]           # (ortalama, en yüksek) ms
    llm: tuple[int | None, int | None]
    tts: tuple[int | None, int | None]
    end_reason: str
    errors: tuple[str, ...]


def _pair(raw: object) -> tuple[int | None, int | None]:
    d = raw if isinstance(raw, dict) else {}

    def ms(v: object) -> int | None:
        return int(v) if isinstance(v, int | float) and 0 <= v < 600_000 else None
    return ms(d.get("avg_ms")), ms(d.get("max_ms"))


def parse_summary(raw: dict) -> CallSummary:
    assistant = str(raw.get("assistant") or "")
    reason = raw.get("end_reason")
    try:
        duration, turns = float(raw.get("duration_s", -1)), int(raw.get("turns", -1))
    except (TypeError, ValueError):
        duration, turns = -1.0, -1
    valid = 1 <= len(assistant) <= 80 and reason in END_REASONS and 0 <= duration <= 7200 and 0 <= turns <= 10_000
    if not valid:
        raise AppError("validation_error", 422, "Görüşme özeti geçersiz")
    errors = tuple(e for e in (raw.get("errors") or [])[:5] if isinstance(e, str) and _CODE.fullmatch(e))
    return CallSummary(assistant, round(duration, 1), turns, _pair(raw.get("stt")), _pair(raw.get("llm")),
                       _pair(raw.get("tts")), reason, errors)
