"""Kiracının asistanı (docs/03 › Asistanlar, docs/07 › Şablon ve çatallama)."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from hisar_core.assistants import DESCRIPTION_MAX, NAME_MAX, RESERVED_SLUGS, Definition, Template, fingerprint
from hisar_core.errors import AppError

MAX_COLLECTIONS = 20
_TR = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "İ": "i", "ö": "o", "ş": "s", "ü": "u",
                     "Ç": "c", "Ğ": "g", "Ö": "o", "Ş": "s", "Ü": "u", "â": "a", "î": "i", "û": "u"})


@dataclass(frozen=True)
class Assistant:
    id: UUID
    slug: str
    name: str
    description: str | None
    template_slug: str | None
    template_version: int | None
    definition: Definition
    collection_ids: tuple[UUID, ...]
    created_at: datetime
    updated_at: datetime
    avatar: str | None = None       # preset:<ikon>-<ton> | upload:<sha kısaltması> | None (ADR-039)
    # Yaşam döngüsü (ADR-043): bu kayıt TASLAK; kanallar etkin yayın sürümünü çalıştırır
    published_version: int | None = None
    published_fingerprint: str | None = None
    published_at: datetime | None = None
    draft_changed_at: datetime | None = None
    test_version: int | None = None     # test ortamının sürümü (ADR-047); published_version = üretim

    @property
    def draft_fingerprint(self) -> str:
        return fingerprint(self.definition, self.collection_ids)

    @property
    def has_unpublished_changes(self) -> bool:
        return self.published_fingerprint != self.draft_fingerprint


def is_verified(assistant: Assistant, catalog: dict[str, Template]) -> bool:
    """"Doğrulanmış şablon" rozeti: şablon doğrulanmış VE tanım şablondakiyle aynı. Talimat ya da araç
    değiştiyse garanti şablona aittir, asistana değil → "özel asistan" (docs/07)."""
    template = catalog.get(assistant.template_slug or "")
    return bool(template and template.verified and template.definition == assistant.definition)


def slug_base(name: str) -> str:
    text = unicodedata.normalize("NFKD", name.translate(_TR)).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:44].strip("-")
    slug = slug if len(slug) >= 3 else f"asistan-{slug}".strip("-")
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


def clean_collection_ids(ids: list[UUID]) -> tuple[UUID, ...]:
    unique = tuple(dict.fromkeys(ids))
    if len(unique) > MAX_COLLECTIONS:
        raise AppError("validation_error", 422, f"En fazla {MAX_COLLECTIONS} koleksiyon bağlanabilir")
    return unique
