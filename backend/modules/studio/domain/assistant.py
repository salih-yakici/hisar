"""Kiracının asistanı (docs/03 › Asistanlar, docs/07 › Şablon ve çatallama): ad, kısa ad ve açıklama kuralları.
Kayıt tipi (`Assistant`) sözleşmede."""
from __future__ import annotations

from hisar_core.errors import AppError
from hisar_core.text import clean_text, slugify
from modules.studio.contract import DESCRIPTION_MAX, NAME_MAX, RESERVED_SLUGS, Assistant

ASSISTANT_SLUG_MIN = 3


def slug_base(name: str) -> str:
    slug = slugify(name)[:44].strip("-")
    slug = slug if len(slug) >= ASSISTANT_SLUG_MIN else f"asistan-{slug}".strip("-")
    return f"{slug}-1" if slug in RESERVED_SLUGS else slug


def clean_name(raw: str) -> str:
    return clean_text(raw, NAME_MAX, "Ad", min_len=1)


def clean_description(raw: str | None) -> str | None:
    return None if raw is None else clean_text(raw, DESCRIPTION_MAX, "Açıklama") or None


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
