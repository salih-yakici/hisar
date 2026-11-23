"""Kendini iyileştiren döngü (ADR-036) — saf kurallar: sohbet cevabına geri bildirim, değerlendirme adayı.

Gizlilik: sohbeti yalnızca sahibi görür (ADR-032). Geri bildirim yöneticiye varsayılan olarak yalnızca SAYI olarak
gider; soru + cevap içeriği ancak kullanıcı o geri bildirimde açıkça paylaşırsa ve kişisel veriler maskelenerek
saklanır. Paylaşılan geri bildirim, yöneticinin değerlendirme setine ekleyebileceği bir ADAY olur.
"""
from __future__ import annotations

from hisar_core.errors import AppError
from modules.conversations.contract import REASONS, FeedbackInput

FEEDBACK_NOTE_MAX = 500
SHARED_QUESTION_MAX = 2000         # eval_cases.question ile aynı
SHARED_ANSWER_MAX = 4000           # eval_cases.expected ile aynı
CANDIDATE_TAG = "geri-bildirim"
CANDIDATES_LIMIT = 100


def clean_feedback(rating: int, reason: str | None, note: str | None, share: bool) -> FeedbackInput:  # noqa: FBT001 DZ2 taban (ADR-094)
    if rating not in (1, -1):
        raise AppError("validation_error", 422, "Puan 1 (beğendim) ya da -1 (beğenmedim) olmalı")
    reason = (reason or "").strip() or None
    if rating == 1:
        reason = None                               # neden yalnızca olumsuz geri bildirimde
    elif reason is not None and reason not in REASONS:
        raise AppError("validation_error", 422, f"Neden şunlardan biri olmalı: {', '.join(REASONS)}")
    note = " ".join((note or "").split()) or None
    if note is not None and len(note) > FEEDBACK_NOTE_MAX:
        raise AppError("validation_error", 422, f"Not en fazla {FEEDBACK_NOTE_MAX} karakter")
    return FeedbackInput(rating, reason, note, bool(share))
