"""Koleksiyon ve doküman kuralları — saf (docs/03 › Koleksiyonlar ve dokümanlar). Tipler ve erişim kuralları
sözleşmede (`modules/knowledge/contract/`)."""
from __future__ import annotations

import unicodedata

from hisar_core.errors import AppError
from modules.knowledge.contract import DocumentSection
from modules.platform.contract import normalize_groups

COLLECTION_NAME_MAX, COLLECTION_DESCRIPTION_MAX = 80, 500


def without_overlap(sections: list[DocumentSection]) -> list[DocumentSection]:
    """Okuma görünümü için parçalar arası örtüşmeyi çıkarır (docs/06: aynı bölümde ~100 token). Parça,
    önceki parçanın sonunu paragraf sınırına kadar tekrar ediyorsa o baş kısım atılır."""
    out: list[DocumentSection] = []
    for s in sections:
        prev = out[-1] if out else None
        content = s.content
        if prev and prev.heading_path == s.heading_path:
            cut = 0
            index = content.find("\n\n")
            while index != -1:
                if prev.content.endswith(content[:index]):
                    cut = index + 2
                index = content.find("\n\n", index + 2)
            content = content[cut:]
        if content.strip():
            out.append(DocumentSection(s.heading_path, s.page_from, s.page_to, content))
    return out


def clean_name(raw: str) -> str:
    name = " ".join(unicodedata.normalize("NFC", raw).split())
    if not 1 <= len(name) <= COLLECTION_NAME_MAX:
        raise AppError("validation_error", 422, f"Ad 1–{COLLECTION_NAME_MAX} karakter olmalı")
    return name


def clean_description(raw: str | None) -> str | None:
    if raw is None:
        return None
    text = unicodedata.normalize("NFC", raw).strip()
    if len(text) > COLLECTION_DESCRIPTION_MAX:
        raise AppError("validation_error", 422, f"Açıklama en fazla {COLLECTION_DESCRIPTION_MAX} karakter")
    return text or None


def clean_groups(groups: list[str] | tuple[str, ...] | None, max_count: int) -> tuple[str, ...]:
    """Kademe listesi; sayı `resource_groups_max` (YT3 K11)."""
    return normalize_groups(list(groups or []), max_count)
