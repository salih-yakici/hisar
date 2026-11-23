"""JSON değerinin biçimi (stdlib): çözülmüş JSON (`object`) tipli daraltılır. `isinstance(x, dict)` öğe türünü
bilinmez bırakır; burada anahtar metin, değer `object`. Domain açık listesinde (ANAYASA §4, `DOMAIN_CORE`): IO yok,
yalnızca `typing`."""
from __future__ import annotations

from typing import TypeGuard


def is_object(value: object) -> TypeGuard[dict[str, object]]:
    """JSON nesnesi (sözlük)."""
    return isinstance(value, dict)


def is_array(value: object) -> TypeGuard[list[object]]:
    """JSON dizisi (liste)."""
    return isinstance(value, list)


def as_object(value: object) -> dict[str, object]:
    """Nesne değilse boş sözlük (eksik ya da biçimsiz alan boş sayılır)."""
    return value if is_object(value) else {}


def as_array(value: object) -> list[object]:
    """Dizi değilse boş liste."""
    return value if is_array(value) else []


def is_mapping(value: object) -> TypeGuard[dict[object, object]]:
    """Anahtarı metin olmayabilecek sözlük (YAML belgesi, JSON dışından gelen değer); anahtar çağıranda denetlenir."""
    return isinstance(value, dict)
