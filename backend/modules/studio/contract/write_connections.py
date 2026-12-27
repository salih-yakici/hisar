"""Sistem başına yazma izni (ARC, ADR-040 eki): asistanın hangi bağlı sistemleri onaylı yazmaya açık. Etkin kümenin
tek kaynağı `write_connections`; studio, harness ve pazaryeri aynı yardımcıyı kullanır, hiçbir yer `mcp_write`'a ya da
listeye tek başına bakmaz."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from hisar_core.json_values import is_array

FIELD = "mcp_write_connections"


class WriteScope(Protocol):
    """Yazma izninin üç alanı (`Definition`; aynı alanları taşıyan tanım kopyaları)."""

    @property
    def mcp(self) -> tuple[str, ...]: ...

    @property
    def mcp_write(self) -> bool: ...

    @property
    def mcp_write_connections(self) -> tuple[str, ...] | None: ...


def write_connections(definition: WriteScope) -> tuple[str, ...]:
    """Etkin küme: yazma araçları kullanılabilen bağlantıların kısa adları, `mcp` sırasıyla ve tekil.

    - `mcp_write` kapalı → her zaman boş; liste dolu olsa da (alt görev `mcp_write`'ı kapatarak daraltır).
    - Liste `None` (ARC öncesi tanım, "alan yok") → seçili bütün bağlantılar.
    - Liste var → liste ∩ `mcp`; boş liste hiçbiri demektir, `None` ile aynı değildir.

    Yalnız asistanın iznidir: aracın ayrıca bağlantının `write_tools` listesinde açık olması, kanalın ve kurum
    kurallarının izin vermesi gerekir."""
    if not definition.mcp_write:
        return ()
    selected = tuple(dict.fromkeys(definition.mcp))
    chosen = definition.mcp_write_connections
    return selected if chosen is None else tuple(slug for slug in selected if slug in chosen)


def carries_write_connections(raw: Mapping[str, Any]) -> bool:
    """Ham tanımda (şablon YAML'ı, pazaryeri paketi) liste var mı: bağlantı seçimi kurumundur, ikisi de taşımaz."""
    return raw.get(FIELD) is not None


def stored_write_connections(value: object) -> tuple[str, ...] | None:
    """Saklı değer: yoksa `None`; liste değilse boş (bozuk kayıt yetkiyi genişletmesin)."""
    if value is None:
        return None
    return tuple(str(slug) for slug in value) if is_array(value) else ()


def put_write_connections(d: dict[str, Any], chosen: tuple[str, ...] | None) -> None:
    """Sözlükte: `None` yazılmaz (eski tanımların parmak izi değişmesin), boş liste yazılır."""
    if chosen is None:
        d.pop(FIELD, None)
    else:
        d[FIELD] = list(chosen)


def checked_write(definition: WriteScope, mcp: tuple[str, ...]) -> tuple[bool, tuple[str, ...] | None]:
    """Doğrulanmış (`mcp_write`, liste): liste `mcp`'ye daraltılır; açılacak bağlantı kalmadıysa yazma kapalıdır."""
    chosen = definition.mcp_write_connections
    if chosen is None:
        return bool(definition.mcp_write) and bool(mcp), None
    kept = tuple(slug for slug in mcp if slug in chosen)
    return bool(definition.mcp_write) and bool(kept), kept
