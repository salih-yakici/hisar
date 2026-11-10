"""Sesli görüşme analizi (SES S6b, ADR-089 ek 3): voice-worker'ın kuyruğu ve iş akışı adı, analiz durumları."""
from __future__ import annotations

__all__ = ["CALL_QUEUE", "CALL_WORKFLOW", "ANALYSIS_STATUSES", "CHECK_RESULTS"]

CALL_QUEUE = "voice-call"                  # BATCH_APP (hisar-voice) içinde, kurum başına bölümlü
CALL_WORKFLOW = "voice.call_analysis"
ANALYSIS_STATUSES = ("none", "pending", "done", "failed", "skipped")
CHECK_RESULTS = ("uydu", "uymadi", "gecersiz")
