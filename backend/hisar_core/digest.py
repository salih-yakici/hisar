"""Kanonik JSON ve özeti (DZ4 §F, §G): anahtar sırası önemsiz, aynı değer → aynı bayt → aynı SHA-256.

Kayıtlı özetler (idempotency istek özeti, asistan parmak izi, skill içeriği, model listesi, onay hedefi) bugünkü
`json.dumps(sort_keys=True, ensure_ascii=…, default=…)` biçimine bağlı; bu yüzden RFC 8785 değil stdlib `json`.
Çıktı eski kopyalarla bayt bayt aynıdır (`tests/core/test_digest.py`). Kesme (`[:32]`) çağıranda."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any


def canonical_json(obj: object, *, default: Callable[[Any], Any] | None = None, ensure_ascii: bool = False) -> bytes:
    """`default`: JSON'a doğrudan girmeyen değerin (UUID, tarih) metni, ör. `str`. `ensure_ascii`: eski ASCII
    biçimli özetler (bağlantı istek özeti, LiteLLM dağıtım özeti) değişmesin diye."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=ensure_ascii, default=default).encode()


def canonical_digest(obj: object, *, default: Callable[[Any], Any] | None = None, ensure_ascii: bool = False) -> str:
    """Kanonik JSON'un SHA-256 özeti (onaltılık, 64 karakter)."""
    return hashlib.sha256(canonical_json(obj, default=default, ensure_ascii=ensure_ascii)).hexdigest()
