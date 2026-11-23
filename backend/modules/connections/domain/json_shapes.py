"""Dış JSON belgesinin (OpenAPI spec, araç şeması, kural argümanı) biçimi: `isinstance` öğe türünü bilinmez bırakır.
`hisar_core.json_values` domain açık listesinde değil (§4); değer dış veri (`Any`)."""
from __future__ import annotations

from typing import Any, TypeGuard


def is_object(value: object) -> TypeGuard[dict[str, Any]]:
    """JSON nesnesi."""
    return isinstance(value, dict)


def is_array(value: object) -> TypeGuard[list[Any]]:
    """JSON dizisi."""
    return isinstance(value, list)
