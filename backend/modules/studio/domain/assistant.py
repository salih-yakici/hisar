"""Kiracının asistanı (docs/03 › Asistanlar, docs/07 › Şablon ve çatallama): ad, kısa ad ve açıklama kuralları.
Kayıt tipi (`Assistant`) sözleşmede."""
from __future__ import annotations

import unicodedata

from hisar_core.errors import AppError
from hisar_core.text import slugify
from modules.studio.contract import DESCRIPTION_MAX, NAME_MAX, RESERVED_SLUGS, Assistant

ASSISTANT_SLUG_MIN = 3


def slug_base(name: str) -> str:
    slug = slugify(name)[:44].strip("-")
    slug = slug if len(slug) >= ASSISTANT_SLUG_MIN else f"asistan-{slug}".strip("-")
    return f"{slug}-1" if slug in RESERVED_SLUGS else slug


def clean_name(raw: str) -> str:
    name = " ".join(unicodedata.normalize("NFC", raw).split())
    if not 1 <= len(name) <= NAME_MAX:
        raise AppError("validation_error", 422, f"Ad 1–{NAME_MAX} karakter olmalı")
    return name


def clean_description(raw: str | None) -> str | None:
    if raw is None:
        return None
    text = " ".join(unicodedata.normalize("NFC", raw).split())
    if len(text) > DESCRIPTION_MAX:
        raise AppError("validation_error", 422, f"Açıklama en fazla {DESCRIPTION_MAX} karakter")
    return text or None


def unique_slug(base: str, taken: set[str]) -> str:
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


def found(assistant: Assistant | None) -> Assistant:
    if assistant is None:
        raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
    return assistant
