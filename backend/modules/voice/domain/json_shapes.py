"""Dış JSON'un (modelin analiz yanıtı, voice-agent görüşme özeti) biçimi: `isinstance` öğe türünü bilinmez bırakır.
`hisar_core.json_values` domain açık listesinde değil (§4); değer dış veri (`Any`). Eksik ya da biçimsiz alan çoğu
yerde boş sayılır: `as_object` / `as_array`."""
from __future__ import annotations

from typing import Any, TypeGuard


def is_object(value: object) -> TypeGuard[dict[str, Any]]:
    """JSON nesnesi."""
    return isinstance(value, dict)


def as_object(value: object) -> dict[str, Any]:
    """Nesne değilse boş sözlük."""
    return value if is_object(value) else {}


def is_array(value: object) -> TypeGuard[list[Any]]:
    """JSON dizisi."""
    return isinstance(value, list)


def as_array(value: object) -> list[Any]:
    """Dizi değilse boş liste."""
    return value if is_array(value) else []
