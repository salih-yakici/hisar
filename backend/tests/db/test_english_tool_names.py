"""Göç 0076 (EN adım 1): kayıtlı veride eski araç adları çevrilir, kullanıcının düz metni bozulmaz."""
import importlib.util
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "migrations" / "versions" / "0076_english_tool_names.py"
_spec = importlib.util.spec_from_file_location("migration_0076", _PATH)
migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(migration)


def test_tool_names_and_paths_are_translated():
    text = "Önce dosyalari_listele ile girdi/ altına bak, kod_calistir ile cikti/rapor.pdf üret; hatirlananlar oku."
    assert migration._text(text) == ("Önce list_files ile input/ altına bak, run_code ile output/rapor.pdf üret; "
                                     "recall oku.")


def test_ordinary_words_stay():
    text = "Giriş girdi ve çıktı cikti önceki hatırla; a/cikti/b yolu."
    assert migration._text(text) == text


def test_tool_reference_prefix():
    assert migration._tool_ref("asistan:politika/kod_calistir") == "assistant:politika/run_code"
