"""Kanonik özet (DZ4 adım 8): `hisar_core.digest` eski kopyalarla (`json.dumps(sort_keys=True, …)` + `hashlib.sha256`)
bayt bayt aynı. Kayıtlı özetlerin sabit değerleri her modülün `test_recorded_digests.py`'sinde."""
from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from uuid import UUID

import pytest

from hisar_core.digest import canonical_digest, canonical_json

U = UUID("00000000-0000-0000-0000-00000000000a")
T = datetime(2026, 11, 23, 12, 0, tzinfo=UTC)
V = {"ad": "Şükrü Öztürk", "b": [1, 2.5, None, True], "a": {"z": "ı", "y": U, "x": T}}
W = {"ad": "Şükrü", "b": [1, 2.5, None, True], "a": {"z": "ı"}}


@pytest.mark.parametrize(("default", "ensure_ascii", "value"), [(None, False, W), (str, False, V), (str, True, V),
                                                                 (None, True, W)])
def test_canonical_json_is_the_old_dumps_byte_for_byte(default, ensure_ascii, value):
    old = json.dumps(value, sort_keys=True, ensure_ascii=ensure_ascii, default=default).encode()
    assert canonical_json(value, default=default, ensure_ascii=ensure_ascii) == old
    assert canonical_digest(value, default=default, ensure_ascii=ensure_ascii) == hashlib.sha256(old).hexdigest()


def test_key_order_does_not_change_the_digest():
    assert canonical_digest({"a": 1, "b": {"y": 2, "x": 3}}) == canonical_digest({"b": {"x": 3, "y": 2}, "a": 1})
