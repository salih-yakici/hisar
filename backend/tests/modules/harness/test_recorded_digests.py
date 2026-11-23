"""Kayıtlı özetler değişmez (DZ4 adım 8, `hisar_core.digest`): sabit değerler eski kopyanın bu girdideki çıktısı."""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from modules.harness.domain.tasks import write_digest
from modules.harness.services.run_service import _fingerprint

U = UUID("00000000-0000-0000-0000-00000000000a")
T = datetime(2026, 11, 23, 12, 0, tzinfo=UTC)
V = {"ad": "Şükrü Öztürk", "b": [1, 2.5, None, True], "a": {"z": "ı", "y": U, "x": T}}


def test_run_request_and_auto_write_digests():
    assert _fingerprint(V) == "fa2da9f3055176854f93ce0b5d7229cb25be9a9d705baf077dbe23aae6e1a1fc"
    assert write_digest("jira", "createIssue", V) == "495d5e6980ebdbcc2c446e638517c624f0ff289ebc20a3a4dc44a1f4afd7aa43"
