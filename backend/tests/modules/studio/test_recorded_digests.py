"""Kayıtlı özetler değişmez (DZ4 adım 8, `hisar_core.digest`): sabit değerler eski kopyanın bu girdideki çıktısı."""
from __future__ import annotations

from modules.studio.domain.dependencies import mock_hash


def test_recorded_tool_schema_digest():
    schema = {"type": "object", "properties": {"ç": {"type": "string"}}}
    assert mock_hash("Açıklama ş", schema) == "bd7b27b15926922a7d791c549babacc5"
