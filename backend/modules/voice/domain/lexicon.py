"""Sözlük kuralları (SES S3): kurum kaydının doğrulaması, yazıya dökmede Whisper ipucu metni ve merkezi sözlüğün
(ADR-088 ek: `catalog/voices/lexicon/*.yaml`) doğrulaması. Saf."""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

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


class CentralLexiconError(ValueError):
    """Merkezi sözlük dosyası bozuk: süreç açılmaz (yanlış okunuş sessizce dağıtılmasın)."""


def parse_central(files: Sequence[tuple[str, Any]]) -> list[CentralTerm]:
    """`files`: (dosya adı, YAML içeriği). Biçim: `entries: [{term, reading, case_sensitive?, stem?}]`. Yazılış
    kurum kaydıyla aynı kurala uyar; aynı yazılış (harf duyarsız) iki kez olamaz — yalnızca
    ikisi de harf duyarlıysa ve harfleri farklıysa ("Sn." sayın · "sn." saniye)."""
    out: list[CentralTerm] = []
    seen: dict[str, str] = {}           # yazılış → yeri (hata mesajı)
    for name, data in files:
        rows = (data or {}).get("entries") if isinstance(data, dict) else None
        if not isinstance(rows, list):
            raise CentralLexiconError(f"{name}: 'entries' listesi yok")
        for i, row in enumerate(rows):
            where = f"{name}#{i + 1}"
            if not isinstance(row, dict) or set(row) - {"term", "reading", "case_sensitive", "stem"}:
                raise CentralLexiconError(f"{where}: kayıt yalnızca term, reading, case_sensitive, stem içerir")
            term = " ".join(str(row.get("term", "")).split())
            reading = " ".join(str(row.get("reading", "")).split())
            if not 1 <= len(term) <= TERM_MAX or not _TERM.fullmatch(term):
                raise CentralLexiconError(f"{where}: yazılış geçersiz: {term!r}")
            if not 1 <= len(reading) <= READING_MAX:
                raise CentralLexiconError(f"{where}: okunuş 1–{READING_MAX} karakter: {term!r}")
            flags = (row.get("case_sensitive", True), row.get("stem", False))
            if not all(isinstance(f, bool) for f in flags):
                raise CentralLexiconError(f"{where}: case_sensitive ve stem true / false")
            clash = next((o for o in out if o.term.casefold() == term.casefold()
                          and (o.term == term or not (o.case_sensitive and flags[0]))), None)
            if clash is not None:           # yalnızca harfi farklı iki harf duyarlı kayıt olabilir: "Sn." · "sn."
                raise CentralLexiconError(f"{where}: {term!r} zaten var ({seen[clash.term]})")
            seen[term] = where
            out.append(CentralTerm(term, reading, *flags))
    return out
