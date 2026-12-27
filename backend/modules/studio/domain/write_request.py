"""Asistan kaydetme isteğinde sistem başına yazma izni (ARC, ADR-040 eki): isteğin ve kayıtlı taslağın birleşimi. Saf;
IO yok. İzin kendiliğinden genişlemez: listeyi bilmeyen istemci kayıtlı listeyi `None`'a döndüremez, yazması açık eski
asistana eklenen sistem kapalı başlar."""
from __future__ import annotations

from dataclasses import replace

from modules.studio.contract import Definition, write_connections


def requested_write(definition: Definition, previous: Definition | None) -> Definition:
    """İstekteki tanım → yazma alanları tutarlı tanım. İstekte liste varsa `mcp_write` ondan türetilir; yoksa (`null`
    "alan yok" sayılır, "hepsi" değil) `previous` (kayıtlı taslak) belirler; o da eskiyse alan `None` kalır."""
    chosen = definition.mcp_write_connections
    if chosen is None and previous is not None:
        chosen = _carried(definition, previous)
    if chosen is None:
        return definition
    kept = tuple(slug for slug in dict.fromkeys(definition.mcp) if slug in chosen)
    return replace(definition, mcp_write=bool(kept), mcp_write_connections=kept)


def _carried(definition: Definition, previous: Definition) -> tuple[str, ...] | None:
    """Listesiz istekte geçerli liste: kayıtlı liste sürer (`mcp_write: false` boşaltır). Kayıt eski (`None`) ve
    yazması açıkken sistem seçimi değişirse açık listeye geçilir: eskiler açık, yeni eklenen kapalı."""
    if previous.mcp_write_connections is not None:
        return write_connections(previous) if definition.mcp_write else ()
    changed = set(definition.mcp) != set(previous.mcp)
    return write_connections(previous) if definition.mcp_write and previous.mcp_write and changed else None
