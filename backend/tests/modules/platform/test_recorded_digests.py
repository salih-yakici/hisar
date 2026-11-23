"""Kayıtlı özetler değişmez (DZ4 adım 8, `hisar_core.digest`): sabit değerler eski kopyanın bu girdideki çıktısı."""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from modules.platform.contract.core import digest
from modules.platform.domain.api_key import request_fingerprint

U = UUID("00000000-0000-0000-0000-00000000000a")
T = datetime(2026, 11, 23, 12, 0, tzinfo=UTC)
V = {"ad": "Şükrü Öztürk", "b": [1, 2.5, None, True], "a": {"z": "ı", "y": U, "x": T}}


def test_approval_target_and_idempotency_request_digests():
    assert digest(V) == "fa2da9f3055176854f93ce0b5d7229cb"
    w = {"ad": "Şükrü", "b": [1, 2.5, None, True], "a": {"z": "ı"}}
    assert request_fingerprint(w) == "a78324a7b33abc34b38eb16a6bf7cba9d62abd537c3421b0ab1ed67296d82dff"
