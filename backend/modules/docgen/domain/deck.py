"""`Deck` denetimi (SM): şema sürümü, şablon seçimi, slayt sayısı (kısıttan), konuşmacı notu ve her slaytın yerleşim /
ızgara denetimi. Sonuç çizim planıdır; çizim ve önizleme yalnızca denetlenmiş planı kullanır."""
from __future__ import annotations

from uuid import UUID

from modules.docgen.contract import DECK_SCHEMA_VERSION, DEFAULT_TEMPLATE, Deck, DeckError
from modules.docgen.domain.catalog import SlidePlan, expand
from modules.docgen.domain.parts import TITLE_MAX
from modules.docgen.domain.text import check_count, check_optional, check_text

NOTES_MAX = 3000


def check_deck(deck: Deck, slides_max: int) -> tuple[SlidePlan, ...]:
    """`slides_max`: `presentation_slides_max` kısıtı (kurumun etkin değeri, çağıran okur). İlk ihlal `DeckError`."""
    if deck.schema_version != DECK_SCHEMA_VERSION:
        raise DeckError("schema_version", f"Sunum şema sürümü {DECK_SCHEMA_VERSION} olmalı.")
    if not isinstance(deck.template, UUID) and deck.template != DEFAULT_TEMPLATE:
        raise DeckError("template", f"Şablon '{DEFAULT_TEMPLATE}' ya da kurum şablonunun kimliği olmalı.")
    check_text("title", deck.title, TITLE_MAX)
    check_count("slides", len(deck.slides), 1, slides_max, "slayt")
    plans: list[SlidePlan] = []
    for i, slide in enumerate(deck.slides):
        check_optional(f"slides[{i}].notes", slide.notes, NOTES_MAX)
        plans.append(expand(f"slides[{i}]", slide))
    return tuple(plans)


FILENAME_MAX = 80
_KEEP = frozenset(" -_")


def deck_filename(title: str) -> str:
    """Sunum başlığından güvenli dosya adı: harf, rakam, boşluk, tire ve alt çizgi; boşluklar sadeleşir, en çok
    `FILENAME_MAX` karakter; boş kalırsa `sunum`. Uzantı `.pptx`."""
    kept = "".join(c if c.isalnum() or c in _KEEP else " " for c in title)
    name = " ".join(kept.split())[:FILENAME_MAX].strip()
    return f"{name or 'sunum'}.pptx"
