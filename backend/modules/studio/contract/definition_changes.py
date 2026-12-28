"""İki asistan tanımı arasında değişen ayarların adı (IAK sürüm 3). Dört göz özeti (`domain/four_eyes.py`) aynı
`shown_fields`'ı kullanır; o özet değer de taşır ve kısaltılır, buradaki liste yalnızca addır ve kesilmez."""
from __future__ import annotations

from collections.abc import Collection
from typing import Any
from uuid import UUID

from modules.studio.contract.definition import Definition
from modules.studio.contract.write_connections import FIELD, write_connections

COLLECTIONS = "collections"


def shown_fields(definition: Definition) -> dict[str, Any]:
    """Üst düzey alanlar; yazma satırı saklı listeyi değil etkin kümeyi gösterir."""
    d = definition.to_dict()
    d.pop(FIELD, None)
    writable = write_connections(definition)
    return {**d, FIELD: list(writable)} if writable else d


def differing(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    """Değeri farklı ya da yalnızca birinde olan alanlar, ada göre sıralı."""
    return [k for k in sorted(old.keys() | new.keys()) if old.get(k) != new.get(k)]


def changed_fields(before: Definition, after: Definition, before_collections: Collection[UUID],
                   after_collections: Collection[UUID]) -> list[str]:
    """Değişen alanların adı; koleksiyonlar parmak izindeki gibi sırasız karşılaştırılır ve sonda yer alır."""
    names = differing(shown_fields(before), shown_fields(after))
    return names if sorted(before_collections) == sorted(after_collections) else [*names, COLLECTIONS]
