"""Tür denetimi: tek CI kapısı (ANAYASA §4.2.10, §15; ADR-094; DZ2 B3, TL 2026-11-23 "Hatalı dosyalar tabanda").

pyright (`tools/pyright/`, kilitli 1.1.414) `--outputjson` ile koşar; test çıkış koduna değil tabana bakar (çıkış kodu
2–4: araç / yapılandırma hatası, kırmızı). Tabanlar tam eşitlikle:
- `pyright_errors.json`: dosya → "kapsayan ad [kural]" → sayı (satır pyright'tan, kapsayan ad AST'den). Tabanda olmayan
  dosyada hata, sayının artması ya da düşüp tabanın güncellenmemesi kırmızı.
- `pyright_standard.json`: standart kipteki eski dosyalar; `include` altındaki her dosya ya burada ya `strict` listesindeki
  bir yolun altında. Yeni dosya tabana giremez → strict.
- `type_ignore.json`: `# type: ignore` / `# pyright: ignore` (dosya → kapsayan ad); yenisi giremez.
Satır bastırma ve `# pyright: basic` yazılmaz. Boşaltan DZ4 adım 11.
"""
from __future__ import annotations

import ast
import io
import json
import re
import subprocess
import tokenize
import tomllib
from collections import Counter
from functools import cache
from pathlib import Path

import pytest

from tests.baseline import assert_baseline
from tests.test_ruff_baseline import _scope_at, _scopes

BACKEND = Path(__file__).resolve().parents[1]
PYRIGHT = BACKEND.parent / "tools" / "pyright" / "node_modules" / ".bin" / "pyright"
PYRIGHT_TIMEOUT_S = 600
TOOL_FAILURE = (2, 3, 4)          # pyright: 2 ölümcül hata, 3 yapılandırma hatası, 4 geçersiz komut satırı
INCLUDE = ["hisar_core", "modules", "apps", "scripts"]
IGNORE_COMMENT = re.compile(r"#\s*(type|pyright)\s*:\s*ignore\b")
# Dosya düzeyi pyright yorumu: kip düşürme (`basic`, `off`, `standard`) ve kural ayarı (`reportX=false|none|warning|
# information`) hatayı tabandan gizler (pyright docs/comments.md). Yalnızca tek başına `# pyright: strict` serbest;
# `# pyright: ignore` ayrıca `type_ignore.json`'da sayılır.
PYRIGHT_COMMENT = re.compile(r"#\s*pyright\s*:\s*(?P<body>.*)$")
SKIP_PARTS = frozenset({".venv", "node_modules", "__pycache__"})


def config(root: Path) -> dict:
    return tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["pyright"]


def included(root: Path) -> list[str]:
    return sorted(f.relative_to(root).as_posix() for d in config(root)["include"] for f in (root / d).rglob("*.py")
                  if "__pycache__" not in f.parts)


def _under(rel: str, paths: list[str]) -> bool:
    return any(rel == p or rel.startswith(p.rstrip("/") + "/") for p in paths)


def run_pyright(root: Path) -> dict:
    if not PYRIGHT.is_file():
        pytest.fail("pyright kurulu değil: npm ci --prefix tools/pyright (ANAYASA §8)")
    out = subprocess.run([str(PYRIGHT), "--outputjson"], cwd=root, capture_output=True, text=True,
                         timeout=PYRIGHT_TIMEOUT_S, check=False)
    assert out.returncode not in TOOL_FAILURE, f"pyright çalışamadı (çıkış {out.returncode}): {out.stderr[-2000:]}"
    return json.loads(out.stdout)


def errors(root: Path, report: dict) -> Counter[tuple[str, str]]:
    found: Counter[tuple[str, str]] = Counter()
    scopes: dict[str, list[tuple[int, int, str]]] = {}
    for diag in report["generalDiagnostics"]:
        if diag["severity"] != "error":
            continue
        path = Path(diag["file"])
        rel = path.resolve().relative_to(root.resolve()).as_posix()
        if rel not in scopes:
            scopes[rel] = _scopes(ast.parse((root / rel).read_text(encoding="utf-8")))
        scope = _scope_at(scopes[rel], diag["range"]["start"]["line"] + 1)
        found[(rel, f"{scope} [{diag.get('rule') or 'error'}]")] += 1
    return found


def comments(root: Path, rels: list[str], pattern: re.Pattern) -> Counter[tuple[str, str]]:
    found: Counter[tuple[str, str]] = Counter()
    for rel in rels:
        source = (root / rel).read_text(encoding="utf-8")
        scopes = _scopes(ast.parse(source))
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type == tokenize.COMMENT and (m := pattern.search(tok.string)):
                found[(rel, f"{_scope_at(scopes, tok.start[0])} [{m.group(1)}]")] += 1
    return found


def pyright_directives(root: Path, rels: list[str]) -> Counter[tuple[str, str]]:
    """`include` altında `strict` dışındaki her `# pyright:` yorumu (kural ayarı, kip düşürme, satır bastırma)."""
    found: Counter[tuple[str, str]] = Counter()
    for rel in rels:
        source = (root / rel).read_text(encoding="utf-8")
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type == tokenize.COMMENT and (m := PYRIGHT_COMMENT.search(tok.string)):
                body = m["body"].split("#")[0].strip()
                if body != "strict":
                    found[(rel, body)] += 1
    return found


def pyright_configs(root: Path) -> list[str]:
    """`pyrightconfig.json` pyproject'teki `[tool.pyright]`'ı geçersiz kılar; yapılandırma tek kaynaklı."""
    return sorted(f.relative_to(root).as_posix() for f in root.rglob("pyrightconfig.json")
                  if not SKIP_PARTS.intersection(f.parts))


def standard_files(root: Path) -> Counter[tuple[str, str]]:
    strict = config(root).get("strict", [])
    return Counter({(rel, "standart"): 1 for rel in included(root) if not _under(rel, strict)})


@cache
def backend_report() -> dict:
    return run_pyright(BACKEND)


def test_pyright_errors_equal_the_baseline():
    assert_baseline("pyright_errors", errors(BACKEND, backend_report()))


def test_every_file_is_standard_baseline_or_strict():
    assert_baseline("pyright_standard", standard_files(BACKEND))


def test_type_ignores_equal_the_baseline():
    assert_baseline("type_ignore", comments(BACKEND, included(BACKEND), IGNORE_COMMENT))


def test_pyright_config_and_no_mode_downgrade():
    cfg = config(BACKEND)
    assert cfg["include"] == INCLUDE
    assert cfg["typeCheckingMode"] == "standard" and cfg["reportUnnecessaryTypeIgnoreComment"] == "error"
    assert not {"exclude", "ignore"} & set(cfg), "denetim dışı yol yok; hata tabanda (TL 2026-11-23)"
    assert pyright_directives(BACKEND, included(BACKEND)) == Counter(), "dosya düzeyi pyright yorumu yazılmaz"
    assert pyright_configs(BACKEND) == [], "pyrightconfig.json yok; yapılandırma pyproject.toml [tool.pyright]"


# --- Kırmızı örnekler (geçici dizinde) ------------------------------------------------------------------------------

def _project(root: Path, files: dict[str, str], strict: list[str] | None = None) -> Path:
    (root / "pyproject.toml").write_text(
        f'[tool.pyright]\ninclude = ["pkg"]\npythonVersion = "3.12"\ntypeCheckingMode = "standard"\n'
        f'strict = {json.dumps(strict or [])}\nreportUnnecessaryTypeIgnoreComment = "error"\n', encoding="utf-8")
    for rel, body in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(body, encoding="utf-8")
    return root


def test_type_errors_are_keyed_by_scope_and_rule(tmp_path):
    root = _project(tmp_path, {
        "pkg/a.py": ("def f() -> int:\n    return 'x'\n"
                     "class C:\n    def g(self) -> None:\n        len(1)\n        len(2)\n"
                     "y: int = 1  # type: ignore\n"),
        "pkg/new.py": "X = 1\n",
    }, strict=["pkg/new.py"])
    found = errors(root, run_pyright(root))
    assert found == Counter({("pkg/a.py", "f [reportReturnType]"): 1, ("pkg/a.py", "C.g [reportArgumentType]"): 2,
                             ("pkg/a.py", "<module> [reportUnnecessaryTypeIgnoreComment]"): 1})
    assert comments(root, included(root), IGNORE_COMMENT) == Counter({("pkg/a.py", "<module> [type]"): 1})
    assert standard_files(root) == Counter({("pkg/a.py", "standart"): 1})


def test_pyright_tool_failure_is_red(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[tool.pyright]\ntypeCheckingMode = 7\n", encoding="utf-8")
    (tmp_path / "pyrightconfig.json").write_text("{ bozuk", encoding="utf-8")
    with pytest.raises(AssertionError, match="pyright çalışamadı"):
        run_pyright(tmp_path)


def test_pyright_directives_and_config_files_are_red(tmp_path):
    root = _project(tmp_path, {"pkg/a.py": ("# pyright: strict\n# pyright: basic\n"
                                            "# pyright: reportArgumentType=false, reportReturnType=warning\n"
                                            "x: int = 'a'  # pyright: ignore[reportAssignmentType]\n"
                                            "s = '# pyright: off'\n"),
                               "pkg/sub/pyrightconfig.json": "{}"})
    assert pyright_directives(root, included(root)) == Counter({
        ("pkg/a.py", "basic"): 1, ("pkg/a.py", "reportArgumentType=false, reportReturnType=warning"): 1,
        ("pkg/a.py", "ignore[reportAssignmentType]"): 1})
    assert pyright_configs(root) == ["pkg/sub/pyrightconfig.json"]
