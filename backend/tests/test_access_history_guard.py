"""EG mimari kuralı: kişinin etkin izinlerini yazan her işlev (`set_permissions`, `touch_login`) aynı işlevde erişim
farkını da kaydeder (`record_access`). Yeni bir yazım yolu geçmişi atlayamaz."""
import ast
from pathlib import Path

MODULES = Path(__file__).resolve().parents[1] / "modules"
WRITERS = {"set_permissions", "touch_login"}


def _calls(node: ast.AST) -> set[str]:
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            out.add(f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", ""))
    return out


def test_every_permission_write_records_access():
    offenders = []
    for path in MODULES.rglob("*.py"):
        if "adapters" in path.parts or "ports" in path.parts:
            continue                                    # tanım ve Postgres uygulaması
        for fn in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef):
                calls = _calls(fn)
                if calls & WRITERS and "record_access" not in calls:
                    offenders.append(f"{path.relative_to(MODULES)}:{fn.lineno} {fn.name}")
    assert offenders == []
