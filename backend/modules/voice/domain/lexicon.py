"""Kurum sözlüğü kuralları (SES S3): kaydın doğrulaması ve yazıya dökmede Whisper ipucu metni. Saf."""
from __future__ import annotations

import re
from collections.abc import Sequence

from hisar_core.errors import AppError
from modules.voice.contract import LEXICON_KINDS, LexiconEntry, LexiconInput

TERM_MAX, READING_MAX, NOTE_MAX = 80, 200, 200
PROMPT_TERMS_MAX = 600                  # ipucu metninde kurum terimlerine ayrılan pay (Whisper ~224 token)
_TERM = re.compile(r"[\wÇĞİÖŞÜçğıöşü][\w\s.&+/'’\-ÇĞİÖŞÜçğıöşü]*", re.UNICODE)


def clean_entry(entry: LexiconInput) -> LexiconInput:
    term = " ".join(entry.term.split())
    reading = " ".join((entry.reading or "").split()) or None
    note = " ".join((entry.note or "").split()) or None
    if entry.kind not in LEXICON_KINDS:
        raise AppError("validation_error", 422, "Tür tts ya da stt olmalı")
    if not 1 <= len(term) <= TERM_MAX or not _TERM.fullmatch(term):
        raise AppError("validation_error", 422, f"Yazılış 1–{TERM_MAX} karakter; harf ya da rakamla başlamalı",
                       details=[{"field": "term", "issue": "invalid"}])
    if entry.kind == "tts" and not (reading and len(reading) <= READING_MAX):
        raise AppError("validation_error", 422, f"Telaffuz kaydında okunuş gerekli (en çok {READING_MAX} karakter)",
                       details=[{"field": "reading", "issue": "required"}])
    if note and len(note) > NOTE_MAX:
        raise AppError("validation_error", 422, f"Not en çok {NOTE_MAX} karakter")
    return LexiconInput(entry.kind, term, reading if entry.kind == "tts" else None,
                        entry.case_sensitive if entry.kind == "tts" else False, note)


def whisper_prompt(entries: Sequence[LexiconEntry], user_prompt: str | None, limit: int) -> str | None:
    """Kurumun tanınacak kelimeleri + kullanıcının ipucu. Kurum terimleri önce (yazım biçimini öğretir), toplam
    `limit` karakter; sığmayan terim eklenmez."""
    terms: list[str] = []
    size = 0
    for e in entries:
        if e.kind != "stt":
            continue
        size += len(e.term) + 2
        if size > min(PROMPT_TERMS_MAX, limit):
            break
        terms.append(e.term)
    head = ", ".join(terms)
    prompt = ". ".join(p for p in (head, (user_prompt or "").strip()) if p)
    return prompt[:limit] or None
