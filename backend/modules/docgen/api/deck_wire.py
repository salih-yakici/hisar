"""`Deck`'in iç HTTP biçimi (SM teslim notu 3): yapı doğrulaması sözleşme tiplerinden `pydantic.TypeAdapter` ile, JSON
yolunda katı kip (metin sayıya çevrilmez); ikinci el yazımı şema yok. Yapı hatası `DeckError`'a çevrilir: yol pydantic
konumundan, neden Türkçe ve hata türüyle — girdi değeri iletiye konmaz (security koşul 9).

docgen-service'in çizim ucu `deck_from_json`'u, çağıranın HTTP istemcisi `deck_to_json`'u kullanır."""
from __future__ import annotations

import json

from pydantic import TypeAdapter, ValidationError

from modules.docgen.contract import Deck, DeckError

DECKS: TypeAdapter[Deck] = TypeAdapter(Deck)
TAGS = frozenset({"layout", "kind", "type"})       # birleşim üyesini seçen alanlar
Loc = tuple[int | str, ...]


def _path(loc: tuple[int | str, ...]) -> str:
    path = ""
    for part in loc:
        if isinstance(part, int):
            path += f"[{part}]"
        elif part[:1].isupper():          # birleşim üyesinin adı (ör. `CoverSlide`): yola girmez
            continue
        else:
            path += f".{part}" if path else part
    return path


def _relevant(errors: list[tuple[Loc, str]]) -> tuple[Loc, str]:
    """Birleşimde ayırıcısı (`layout`, `kind`, `type`) tutmayan üyelerin hataları atlanır: model hangi yerleşimi
    istediyse onun hatası döner. Hiçbir üye tutmuyorsa ilk hata (bilinmeyen yerleşim)."""
    wrong = {loc[:-1] for loc, kind in errors if kind == "literal_error" and loc and loc[-1] in TAGS}
    for loc, kind in errors:
        if not any(loc[:len(prefix)] == prefix for prefix in wrong):
            return loc, kind
    return errors[0]


def deck_from_json(raw: bytes | str) -> Deck:
    """Yapı hatası `DeckError` (yol + tür); geçerli yapının anlam denetimi `domain.check_deck`'te."""
    try:
        return DECKS.validate_json(raw, strict=True)
    except ValidationError as e:
        found = [(tuple(err["loc"]), err["type"]) for err in e.errors(include_url=False, include_input=False)]
        loc, kind = _relevant(found)
        raise DeckError(_path(loc), f"Yapı şemaya uymuyor ({kind}).") from None


def deck_to_json(deck: Deck) -> bytes:
    return json.dumps(DECKS.dump_python(deck, mode="json"), ensure_ascii=False).encode()
