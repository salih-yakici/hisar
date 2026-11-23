"""Sözlük kuralları (SES S3): kurum kaydının doğrulaması, yazıya dökmede Whisper ipucu metni ve merkezi sözlüğün
(ADR-088 ek, operatör konsolu) doğrulaması. Saf."""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from hisar_core.errors import AppError
from modules.voice.contract import CENTRAL_DOMAINS, LEXICON_KINDS, CentralInput, LexiconEntry, LexiconInput, LexiconKind

TERM_MAX, READING_MAX, NOTE_MAX = 80, 200, 200
CENTRAL_TERM_EXISTS = ("central_term_exists", 409, "Bu yazılış merkezi sözlükte zaten var")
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
    if entry.kind == LexiconKind.TTS and not (reading and len(reading) <= READING_MAX):
        raise AppError("validation_error", 422, f"Telaffuz kaydında okunuş gerekli (en çok {READING_MAX} karakter)",
                       details=[{"field": "reading", "issue": "required"}])
    if note and len(note) > NOTE_MAX:
        raise AppError("validation_error", 422, f"Not en çok {NOTE_MAX} karakter")
    tts = entry.kind == LexiconKind.TTS
    return LexiconInput(LexiconKind(entry.kind), term, reading if tts else None, entry.case_sensitive if tts else False,
                        note)


def whisper_prompt(entries: Sequence[LexiconEntry], user_prompt: str | None, limit: int) -> str | None:
    """Kurumun tanınacak kelimeleri + kullanıcının ipucu. Kurum terimleri önce (yazım biçimini öğretir), toplam
    `limit` karakter; sığmayan terim eklenmez."""
    terms: list[str] = []
    size = 0
    for e in entries:
        if e.kind != LexiconKind.STT:
            continue
        size += len(e.term) + 2
        if size > min(PROMPT_TERMS_MAX, limit):
            break
        terms.append(e.term)
    head = ", ".join(terms)
    prompt = ". ".join(p for p in (head, (user_prompt or "").strip()) if p)
    return prompt[:limit] or None


@dataclass(frozen=True)
class CentralTerm:
    """Merkezi sözlük kaydı (yalnızca seslendirme): bütün kurumlarda geçerli, kuruma kopyalanmaz, kurum görmez; kurum
    aynı yazılışı kendi sözlüğüne girerse onunki geçerli. Kısaltmalar varsayılan olarak harf duyarlı ("BES" kaydı
    "bes" kelimesine dokunmaz). `stem`: kök — çekimli biçimi de yakalar, kökten sonraki harfler okunuşa olduğu gibi
    eklenir ("rica" → "ricası", "ricamız")."""
    term: str
    reading: str
    case_sensitive: bool = True
    stem: bool = False


def clean_central(entry: CentralInput) -> CentralInput:
    """Merkezi kayıt kuralları: yazılış kurum kaydıyla aynı, okunuş zorunlu, alan listeden."""
    term = " ".join(entry.term.split())
    reading = " ".join(entry.reading.split())
    if not 1 <= len(term) <= TERM_MAX or not _TERM.fullmatch(term):
        raise AppError("validation_error", 422, f"Yazılış 1–{TERM_MAX} karakter; harf ya da rakamla başlamalı",
                       details=[{"field": "term", "issue": "invalid"}])
    if not 1 <= len(reading) <= READING_MAX:
        raise AppError("validation_error", 422, f"Okunuş gerekli (en çok {READING_MAX} karakter)",
                       details=[{"field": "reading", "issue": "required"}])
    if entry.domain not in CENTRAL_DOMAINS:
        raise AppError("validation_error", 422, "Alan listede yok", details=[{"field": "domain", "issue": "invalid"}])
    return CentralInput(term, reading, entry.case_sensitive, entry.stem, entry.domain)


def central_clash(entry: CentralInput, others: Sequence[CentralTerm]) -> CentralTerm | None:
    """Aynı yazılış (harf duyarsız) bir kez — yalnızca ikisi de harf duyarlı ve harfleri farklıysa iki kayıt olabilir
    ("Sn." sayın · "sn." saniye)."""
    key = entry.term.casefold()
    return next((o for o in others if o.term.casefold() == key
                 and (o.term == entry.term or not (o.case_sensitive and entry.case_sensitive))), None)
