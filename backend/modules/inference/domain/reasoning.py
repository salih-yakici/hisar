"""`models.toml` düşünme tablosunun ayrıştırılması (saf; RE, ADR-026 eki).

Sohbet modeli `[<arka uç>.models."<anahtar>".reasoning]` alt tablosunda düşünme yeteneğini bildirir:
`levels` (desteklenen seviyeler, `ReasoningEffort` sırasıyla, tekrarsız), `default` (alan boşken sunucunun
uyguladığı) ve `suggested` (yeni asistanın ön değeri). Adlar kapalı listeden; `default` ve `suggested` `levels`
içinde. Aksi `ModelCatalogError` (açılışta).
"""
from __future__ import annotations

from typing import Any

from hisar_core.json_values import is_array, is_object
from modules.inference.contract import ModelCatalogError, ModelKind, ReasoningEffort, ReasoningSpec

_FIELDS = {"levels", "default", "suggested"}
_ORDER = tuple(ReasoningEffort)


def parse_reasoning(key: str, spec: dict[str, Any]) -> ReasoningSpec | None:
    """Modelin düşünme yeteneği; tablo yoksa None (alan ekranda görünmez, değer gönderilmez)."""
    raw = spec.get("reasoning")
    if raw is None:
        return None
    where = f"{key}.reasoning"
    if not is_object(raw):
        raise ModelCatalogError(f"{where}: bir tablo olmalı")
    if spec.get("kind") != ModelKind.CHAT:
        raise ModelCatalogError(f"{where}: yalnızca sohbet (chat) modelinde")
    if set(raw) != _FIELDS:
        raise ModelCatalogError(f"{where}: {{ levels, default, suggested }} tablosu olmalı")
    levels = raw["levels"]
    if not is_array(levels) or not levels:
        raise ModelCatalogError(f"{where}.levels: boş olmayan liste olmalı")
    efforts = tuple(_effort(f"{where}.levels", level) for level in levels)
    if list(efforts) != sorted(set(efforts), key=_ORDER.index):
        raise ModelCatalogError(f"{where}.levels: tekrarsız ve {', '.join(ReasoningEffort)} sırasıyla olmalı")
    default, suggested = _effort(f"{where}.default", raw["default"]), _effort(f"{where}.suggested", raw["suggested"])
    for name, value in (("default", default), ("suggested", suggested)):
        if value not in efforts:
            raise ModelCatalogError(f"{where}.{name}: '{value}' levels içinde olmalı")
    return ReasoningSpec(efforts, default, suggested)


def _effort(where: str, value: object) -> ReasoningEffort:
    if not isinstance(value, str) or value not in _ORDER:
        raise ModelCatalogError(f"{where}: bilinmeyen seviye {value!r}; {', '.join(ReasoningEffort)} olmalı")
    return ReasoningEffort(value)
