"""Hata kodu sözleşmesi (ANAYASA §13 Uç nokta): koddaki her hata kodu docs/03 hata tablosunda bir satırdır.

Ön yüz yarısı `frontend/src/lib/errors.test.ts`: docs/03'teki her kodun Türkçe karşılığı var. İkisi birlikte koddan
kullanıcıya kesintisiz bir zincir kurar. Taranan: `AppError("kod", …)` ve modül düzeyinde `X = ("kod", durum, …)`
sabitleri (`AppError(*X)` ile kullanılanlar). Dışarıdan çalışma anında gelen kodlar taranamaz; ön yüzde bilinmeyen
kod genel mesaja düşer.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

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
    missing = {c: where for c, where in code_codes().items() if c not in documented}
    assert missing == {}, "docs/03 hata tablosuna satır ekle; ön yüzde Türkçe karşılığı errors.ts'e (ANAYASA §13)"


def test_scanner_sees_codes():
    assert len(code_codes()) > 100
