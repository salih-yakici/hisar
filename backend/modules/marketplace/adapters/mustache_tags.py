"""Talimat şablonunun yer tutucuları (MP adım 4 D1): mustache okuma kütüphanede (langchain-core, harness çalışma
anında aynı ayrıştırıcıyla açar); denetim domain'de (`domain/package.py`)."""
from __future__ import annotations

from langchain_core.utils.mustache import ChevronError, tokenize


def mustache_tags(template: str) -> list[tuple[str, str]]:
    """(etiket türü, anahtar) listesi; bozuk şablon ValueError (domain `TagReader` sözleşmesi)."""
    try:
        return list(tokenize(template))
    except ChevronError as exc:
        raise ValueError(str(exc)) from None
