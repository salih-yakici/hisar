"""ops CLI `assistant-export` çıktısı (BK adım 6 düzeltme, reviewer): yalnızca bağlamanın "bulunamadı" istisnası
(`NotFoundError`) operatöre "HATA" satırı ve çıkış 1 olur; beklenmeyen hata (ör. `KeyError`, o da `LookupError`)
yutulmaz, yığın iziyle yükselir. Bağlamanın (kurum / asistan okuma) yerine testte sahte işlev verilir."""
from pathlib import Path

import pytest

from apps.ops_api import cli
from apps.ops_api.wiring import templates


async def test_not_found_prints_error_and_exits_1(monkeypatch, capsys):
    async def missing(tenant_slug, assistant_slug, reason, version, operator):
        raise templates.NotFoundError(f"asistan bulunamadı: {assistant_slug}")
    monkeypatch.setattr(templates, "export_assistant", missing)

    assert await cli.assistant_export("acme", "yok", "izin", None, Path("-"), "operator:test") == 1
    assert capsys.readouterr().out.strip() == "HATA: asistan bulunamadı: yok"


async def test_unexpected_lookup_error_is_not_swallowed(monkeypatch, capsys):
    async def broken(tenant_slug):
        return {}["beklenmeyen"]
    monkeypatch.setattr(templates, "list_assistants", broken)

    with pytest.raises(KeyError, match="beklenmeyen"):
        await cli.assistant_export("acme", None, "izin", None, Path("-"), "operator:test")
    assert "HATA" not in capsys.readouterr().out
