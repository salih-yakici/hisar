"""Metin yardımcıları: ad → kısa ad (URL'de ve kayıtta kullanılan, ASCII; Türkçe harfler sadeleşir; kural sahipleri
uzunluk ve ayrılmış adları kendileri uygular) ve kullanıcı metninin temizliği (`clean_text`, DZ4 §F)."""
from __future__ import annotations

import re
import unicodedata

from hisar_core.errors import AppError

_TR = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "İ": "i", "ö": "o", "ş": "s", "ü": "u",
                     "Ç": "c", "Ğ": "g", "Ö": "o", "Ş": "s", "Ü": "u", "â": "a", "î": "i", "û": "u"})

UNSAFE_CATEGORIES = ("Cc", "Cf", "Cs", "Co")   # kontrol, biçim (görünmez), vekil, özel kullanım
ASCII_SPACE, ASCII_DEL = 0x20, 0x7F     # altı C0 kontrol karakteri; DEL de kontrol


def has_control_chars(text: str) -> bool:
    """C0 kontrol karakteri ya da DEL (başlık / yol enjeksiyonu: CR, LF, NUL …)."""
    return any(ord(c) < ASCII_SPACE or ord(c) == ASCII_DEL for c in text)


def has_unsafe_chars(text: str) -> bool:
    """Ekranda görünmeyen ya da başka ad gibi gösterebilen karakter (kontrol, sıfır genişlik, yön, özel kullanım)."""
    return any(unicodedata.category(c) in UNSAFE_CATEGORIES for c in text)


def slugify(name: str) -> str:
    text = unicodedata.normalize("NFKD", name.translate(_TR)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def normalize_text(raw: object, *, multiline: bool = False) -> str:
    """NFC, boşluklar tek boşluğa (`multiline`: satır sonları korunur, satır içi sadeleşir)."""
    text = unicodedata.normalize("NFC", str(raw or ""))
    if multiline:
        return "\n".join(" ".join(line.split()) for line in text.strip().splitlines()).strip()
    return " ".join(text.split())


def clean_text(raw: object, max_len: int, label: str, *, min_len: int = 0, optional: bool = False,
               multiline: bool = False) -> str:
    """Kullanıcı metni (`normalize_text`) ve uzunluğu: `min_len`–`max_len` dışındaysa `AppError(validation_error)`;
    mesaj çağıranın etiketiyle (`label`: "Ad", "Açıklama" …): alt sınır yoksa "<etiket> en fazla N karakter", varsa
    "<etiket> A–B karakter olmalı". `optional`: boş metin alt sınıra takılmadan "" döner (çağıran `or None` ile boşu
    yok sayar). Başka hata kodu isteyen kural (`tool_rule_invalid`) `normalize_text`'i kullanır."""
    text = normalize_text(raw, multiline=multiline)
    if optional and not text:
        return text
    if not min_len <= len(text) <= max_len:
        raise AppError("validation_error", 422, f"{label} {min_len}–{max_len} karakter olmalı" if min_len
                       else f"{label} en fazla {max_len} karakter")
    return text
