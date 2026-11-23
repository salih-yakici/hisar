"""Grup ağacı göndermelerinin paylaşılan SQL parçaları (DZ4 §F; ANAYASA §4): yalnızca yüklem ve sütun ifadesi.
Tablo adlı SQL her modülün `adapters/pg_*` dosyasında kalır (tablo adı f-string'le kurulamaz). Parametreler `:p`
(grup yolu) ve `:pre` (alt ağaç öneki, `p + "/"`)."""
from __future__ import annotations

IN_TREE = "(g = :p OR starts_with(g, :pre))"
"""`g` grubu `:p`'nin kendisi ya da alt grubu."""
ALL_GROUP_COLUMNS = "allowed_groups || view_groups || edit_groups || delete_groups"
"""Kademeli erişimli kaynağın (YT3) bütün grup dizileri tek dizide."""
