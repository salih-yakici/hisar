"""Grup ağacı göndermelerinin paylaşılan SQL parçaları (DZ4 §F; ANAYASA §4): yalnızca yüklem, atama ifadesi ve
parametre kurucu. Tablo adlı SQL her modülün `adapters/pg_*` dosyasında kalır (tablo adı f-string'le kurulamaz).
Parametreler `:t` (kiracı), `:p` (grup yolu) ve `:pre` (alt ağaç öneki, `p + "/"`): `tree_params`."""
from __future__ import annotations

from uuid import UUID

IN_TREE = "(g = :p OR starts_with(g, :pre))"
"""`g` grubu `:p`'nin kendisi ya da alt grubu."""
GRANT_COLUMNS = ("allowed_groups", "view_groups", "edit_groups", "delete_groups")
"""Kademeli erişimli kaynağın (YT3) grup dizileri."""
ALL_GROUP_COLUMNS = " || ".join(GRANT_COLUMNS)
"""Kademeli erişimli kaynağın bütün grup dizileri tek dizide."""
ONLY_IN_TREE = ("cardinality(allowed_groups) > 0 "
                f"AND NOT EXISTS (SELECT 1 FROM unnest(allowed_groups) g WHERE NOT {IN_TREE})")
"""Kaynak yalnızca bu ağaçtaki gruplara açık: grup silinince kimseye kalmaz (`sole_use`)."""


def touches(columns: str = "allowed_groups") -> str:
    """Yüklem: dizilerden birinde ağaçtan bir grup var. `columns` bir sütun ya da `ALL_GROUP_COLUMNS`."""
    return f"EXISTS (SELECT 1 FROM unnest({columns}) g WHERE {IN_TREE})"


def drop(columns: tuple[str, ...] = ("allowed_groups",)) -> str:
    """`SET` ifadesi: her dizi sütunundan ağaçtaki gruplar çıkar."""
    return ", ".join(f"{c} = ARRAY(SELECT g FROM unnest({c}) g WHERE NOT {IN_TREE})" for c in columns)


def tree_params(tenant_id: UUID, path: str) -> dict[str, object]:
    return {"t": tenant_id, "p": path, "pre": f"{path}/"}
