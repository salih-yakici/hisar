"""Hata kodu sözleşmesi (ANAYASA §13 Uç nokta): koddaki her hata kodu docs/03 hata tablosunda bir satırdır.

Ön yüz yarısı `frontend/src/lib/errors.test.ts`: docs/03'teki her kodun Türkçe karşılığı var. İkisi birlikte koddan
kullanıcıya kesintisiz bir zincir kurar. Taranan: `AppError("kod", …)` ve modül düzeyinde `X = ("kod", durum, …)`
sabitleri (`AppError(*X)` ile kullanılanlar), paylaşılan kod kataloğu ve aktarım izin tabloları. Dışarıdan çalışma
anında gelen kodlar taranamaz; ön yüzde bilinmeyen kod genel mesaja düşer. HTTP durumu da karşılaştırılır (DZ4 adım 2,
ADR-095): her kodun koddaki durumu docs/03'tekiyle aynı ve docs/03'te tek durum (tablo hücresi ve metin içi
"`kod` (durum)" yazımları dahil).
"""
from __future__ import annotations

import ast
import re
from collections import defaultdict
from pathlib import Path

from tests import code_standard_rules as rules

BACKEND = Path(__file__).resolve().parents[1]
CONTRACT = BACKEND.parent / "docs" / "03-api-sozlesmesi.md"
CODE = re.compile(r"^[a-z][a-z0-9_]+$")


def _code_constants(tree: ast.Module) -> dict[str, str]:
    out = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Tuple) and node.value.elts
                and isinstance(node.value.elts[0], ast.Constant) and isinstance(node.value.elts[0].value, str)
                and len(node.value.elts) >= 2 and isinstance(node.value.elts[1], ast.Constant)
                and isinstance(node.value.elts[1].value, int)):
            out |= {t.id: node.value.elts[0].value for t in node.targets if isinstance(t, ast.Name)}
    return out


def code_codes() -> dict[str, str]:
    found: dict[str, str] = {}
    for f in sorted(BACKEND.rglob("*.py")):
        if ".venv" in f.parts or "tests" in f.relative_to(BACKEND).parts[:1]:
            continue
        tree = ast.parse(f.read_text(encoding="utf-8"))
        constants = _code_constants(tree)
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", None)) == "AppError"):
                continue
            first = n.args[0] if n.args else None
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                code = first.value
            elif isinstance(first, ast.Starred) and isinstance(first.value, ast.Name) and first.value.id in constants:
                code = constants[first.value.id]
            else:
                continue
            if CODE.match(code):
                found.setdefault(code, f"{f.relative_to(BACKEND)}:{n.lineno}")
    return found


def test_every_error_code_in_code_is_in_contract():
    documented = set(re.findall(r"^\| `([a-z0-9_]+)` \|", CONTRACT.read_text(encoding="utf-8"), re.MULTILINE))
    found = code_codes() | {c: "katalog / izin tablosu" for c in rules.code_errors(BACKEND)[0]}
    missing = {c: where for c, where in found.items() if c not in documented}
    assert missing == {}, "docs/03 hata tablosuna satır ekle; ön yüzde Türkçe karşılığı errors.ts'e (ANAYASA §13)"


def test_scanner_sees_codes():
    assert len(code_codes()) > 100


INLINE = re.compile(r"`([a-z][a-z0-9_]+)`\s*\(([^)]*)\)")


def contract_statuses() -> dict[str, set[int]]:
    """docs/03'te kod → durumlar: HTTP sütunlu tablolar ve tablo dışındaki "`kod` (durum)" yazımları."""
    statuses: dict[str, set[int]] = defaultdict(set)
    for code, found in rules.doc_errors(CONTRACT)[0].items():
        statuses[code] |= found
    for line in CONTRACT.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            for m in INLINE.finditer(line):
                statuses[m.group(1)] |= {int(n) for n in re.findall(r"\b[1-5]\d\d\b", m.group(2))}
    return statuses


def test_each_code_has_one_status_in_contract():
    many = {c: sorted(s) for c, s in contract_statuses().items() if len(s) > 1}
    assert many == {}, "docs/03: kod tek HTTP durumu taşır; iki anlamlı kod ikiye bölünür (ADR-095)"


def test_status_in_code_matches_contract():
    documented = contract_statuses()
    statuses = rules.code_errors(BACKEND)[0]
    wrong = {c: (sorted(s), sorted(documented[c])) for c, s in statuses.items() if documented.get(c)
             and s != documented[c]}
    assert wrong == {}, "koddaki HTTP durumu docs/03'tekiyle aynı olmalı (kod, docs)"

