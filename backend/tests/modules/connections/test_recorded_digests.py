"""Kayıtlı özetler değişmez (DZ4 adım 8, `hisar_core.digest`): sabit değerler eski kopyanın bu girdideki çıktısı."""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from modules.connections.services.provisioning import request_hash

U = UUID("00000000-0000-0000-0000-00000000000a")
T = datetime(2026, 11, 23, 12, 0, tzinfo=UTC)
V = {"ad": "Şükrü Öztürk", "b": [1, 2.5, None, True], "a": {"z": "ı", "y": U, "x": T}}


def test_connection_request_digest_stays_ascii():
    assert request_hash(V) == "f3899e31ba63189e3f92e98aa784b410b376d8e1aff3bfc8dac7cb9a97bbd84c"
