"""JSON değerinin biçimi (stdlib): çözülmüş JSON (`object`) tipli daraltılır. `isinstance(x, dict)` öğe türünü
bilinmez bırakır; burada anahtar metin, değer `object`."""
from __future__ import annotations

from typing import TypeGuard


def is_object(value: object) -> TypeGuard[dict[str, object]]:
    """JSON nesnesi (sözlük)."""
    return isinstance(value, dict)


def is_array(value: object) -> TypeGuard[list[object]]:
    """JSON dizisi (liste)."""
    return isinstance(value, list)
