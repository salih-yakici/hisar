"""Anayasa §4.2.1: kodda Türkçe terim yok. Tanımlayıcıda Türkçe harf, eski araç adları ve bilinen Türkçe adlar otomatik
yakalanır; yorum, arayüz metni ve model talimatı Türkçe kalır."""
import ast
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TURKISH = re.compile("[çğıöşüÇĞİÖŞÜ]")
FORMER = re.compile(r"\b(kod_calistir|dosya_yaz|dosya_oku|dosyalari_listele|hatirlananlar|arac_ara|skill_oku"
                    r"|asistana_sor|dokuman-asistani|genel-asistan)\b")
FORMER_NAMES = re.compile(r"(^|[/_.-])(analitik|sohbet|gorevler|yonetim|ayarlar|asistanlar|koleksiyonlar|kullanicilar"
                          r"|baslangic|guncelle|ortak|rapor|ozet)([/_.-]|$)")
# Bilinçli istisnalar: eski kayıtları okuyan göçler ve onların testi, eski adımları etiketleyen portal tablosu
ALLOWED = ("backend/migrations/", "backend/tests/db/test_english_tool_names.py", "backend/tests/test_english_code.py",
           "frontend/src/components/shared/chat/step-labels.ts")


def _tracked(*patterns: str) -> list[str]:
    out = subprocess.run(["git", "ls-files", *patterns], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [f for f in out.splitlines() if (ROOT / f).is_file()]


def test_python_identifiers_have_no_turkish_letters():
    found = []
    for f in _tracked("backend/*.py", "evals/*.py", "catalog/*.py", "infra/*.py", ".github/*.py"):
        for node in ast.walk(ast.parse((ROOT / f).read_text(encoding="utf-8"))):
            names = [getattr(node, a, None) for a in ("name", "id", "attr", "arg")]
            found += [(f, n) for n in names if isinstance(n, str) and TURKISH.search(n)]
    assert found == []


def test_former_tool_and_assistant_names_are_gone():
    found = []
    for f in _tracked("backend", "catalog", "evals/patterns", "evals/harness", "frontend/src", "frontend/e2e", "infra"):
        if f.startswith(ALLOWED) or f.endswith((".png", ".pdf", ".woff2", ".jpg", ".ico", ".lock")):
            continue
        if FORMER.search((ROOT / f).read_text(encoding="utf-8", errors="ignore")):
            found.append(f)
    assert found == []


def test_file_names_are_english():
    found = [f for f in _tracked("backend", "catalog", "frontend/src", "frontend/e2e", "infra", ".claude", ".github")
             if not f.startswith(ALLOWED) and FORMER_NAMES.search(f)]
    assert found == []
