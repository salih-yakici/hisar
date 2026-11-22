"""Ruff kod standardı tabanı (ANAYASA §4.2 › Kod standardı, §15.32; ADR-094; DZ2 B1).

Ruff yeni bastırma eklenmesini sınırlayan bir kural taşımıyor (RUF100 yalnızca kullanılmayanı yakalar). Bu test DZ2'nin
seçtiği kodların bütün bastırma biçimlerini **etiketten bağımsız** sayar: satır `# noqa[: <kod>]`, dosya düzeyi
`# ruff: noqa` / `# flake8: noqa`, `# ruff: ignore[...]`, `# ruff: file-ignore[...]`, `# ruff: disable[...]`
(köşeli parantezde kod ya da kural adı; ad koda eşlenir). Anahtar (dosya, kapsayan ad, kural); taban
`baselines/ruff_noqa.json` ile tam eşitlik. `izin (ADR-094): <gerekçe>` etiketli bastırma izin listesidir: tabandan
ayrı sayılır, kural başına tavanı ADR-094 ekinde (aşağıda `ALLOW_CEILINGS`). `per-file-ignores`'ta bu kodlar için
yalnızca `"tests/**"` girdisi bulunabilir.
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

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
# CI kapsamı: backend, evals, infra (voice-agent kendi yapılandırmasıyla, ayrı adım)
SCAN_ROOTS = ("backend", "evals", "infra")
SKIP_PARTS = frozenset({".venv", "node_modules", "__pycache__", ".git"})
SKIP_PREFIXES = ("infra/voice-agent/",)

SELECTED = frozenset({"PLR2004", "FBT001", "FBT002", "PLW0603", "BLE001", "C901", "PLR0915"})
NAMING = re.compile(r"N(?:[89]\d{0,2})?")      # pep8-naming (N8xx, N999) ve önekleri
TESTS_IGNORE = ("tests/**", frozenset({"PLR2004", "FBT"}))
# İzin listesi tavanları (ADR-094 eki): kural grubu → (tavan, izinli dosyalar; None = dosya sınırı yok)
ALLOW_CEILINGS: dict[frozenset[str], tuple[int, frozenset[str] | None]] = {
    frozenset({"FBT001", "FBT002"}): (10, None),
    frozenset({"C901", "PLR0915"}): (4, frozenset({
        "backend/modules/voice/domain/normalize.py",
        "backend/modules/knowledge/domain/documents/parsers/text.py",
        "backend/modules/knowledge/domain/documents/parsers/structure.py",
        "backend/modules/knowledge/domain/chunking.py",
    })),
}
ALLOW_LABEL = re.compile(r"izin \(ADR-094\):\s*\S")

CODE = re.compile(r"[A-Z]+[0-9]*")
NOQA = re.compile(r"#\s*noqa(?![\w-])(?::\s*(?P<codes>[^#]*))?", re.IGNORECASE)
FILE_NOQA = re.compile(r"#\s*(?:ruff|flake8)\s*:\s*noqa(?![\w-])(?::\s*(?P<codes>[^#]*))?", re.IGNORECASE)
RUFF_SUPPRESS = re.compile(r"#\s*ruff\s*:\s*(?P<kind>ignore|file-ignore|disable)\s*\[(?P<items>[^\]]*)\]")
BLANKET = "*"                         # kodsuz bastırma: seçili kodların hepsini kapsar


@cache
def rule_names() -> dict[str, str]:
    """Kural adı → kod (`ruff rule --all`); `ruff: ignore[magic-value-comparison]` gibi adlı biçim için."""
    from ruff.__main__ import find_ruff_bin

    out = subprocess.run([find_ruff_bin(), "rule", "--all", "--output-format", "json"], capture_output=True,
                         text=True, check=True, timeout=60).stdout
    return {r["name"]: r["code"] for r in json.loads(out) if r["code"]}


def _covers(selector: str) -> bool:
    """Seçici (kod, önek, `ALL` ya da kural adı) DZ2'nin seçili kodlarından birini kapsıyor mu."""
    code = rule_names().get(selector, selector)
    return code in ("ALL", BLANKET) or any(c.startswith(code) for c in SELECTED) or bool(NAMING.fullmatch(code))


def _codes(text: str | None) -> list[str]:
    """`noqa:` ardındaki kod listesi (ruff gibi: virgül / boşlukla ayrılmış kodlar, ilk kod olmayan sözcükte biter)."""
    if text is None:
        return [BLANKET]
    out = []
    for word in re.split(r"[\s,]+", text.strip()):
        if not CODE.fullmatch(word):
            break
        out.append(word)
    return out or [BLANKET]


def _scopes(tree: ast.AST) -> list[tuple[int, int, str]]:
    found: list[tuple[int, int, str]] = []

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                name = f"{prefix}{child.name}"
                found.append((child.lineno, child.end_lineno or child.lineno, name))
                visit(child, name + ".")
            else:
                visit(child, prefix)

    visit(tree, "")
    return found


def _scope_at(scopes: list[tuple[int, int, str]], line: int) -> str:
    inner = [(start, name) for start, end, name in scopes if start <= line <= end]
    return max(inner)[1] if inner else "<module>"


def suppressions(path: Path, rel: str) -> tuple[Counter[tuple[str, str]], Counter[tuple[str, str]]]:
    """(taban, izin): (dosya, "kapsayan [kural]") sayısı, yalnızca seçili kodlar."""
    source = path.read_text(encoding="utf-8")
    scopes = _scopes(ast.parse(source))
    base: Counter[tuple[str, str]] = Counter()
    allow: Counter[tuple[str, str]] = Counter()
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type != tokenize.COMMENT:
            continue
        comment, line = tok.string, tok.start[0]
        hits: list[tuple[str, str]] = []
        if m := FILE_NOQA.search(comment):
            hits = [("<file>", c) for c in _codes(m["codes"])]
        elif m := NOQA.search(comment):
            hits = [(_scope_at(scopes, line), c) for c in _codes(m["codes"])]
        for m in RUFF_SUPPRESS.finditer(comment):
            scope = "<file>" if m["kind"] == "file-ignore" else _scope_at(scopes, line)
            items = [i.strip() for i in m["items"].split(",") if i.strip()]
            hits += [(scope, rule_names().get(i, i)) for i in items]
        target = allow if ALLOW_LABEL.search(comment) else base
        for scope, code in hits:
            if _covers(code):
                target[(rel, f"{scope} [{code}]")] += 1
    return base, allow


def scan(repo: Path, roots=SCAN_ROOTS) -> tuple[Counter[tuple[str, str]], Counter[tuple[str, str]]]:
    base: Counter[tuple[str, str]] = Counter()
    allow: Counter[tuple[str, str]] = Counter()
    for root in roots:
        for f in sorted((repo / root).rglob("*.py")):
            rel = f.relative_to(repo).as_posix()
            if SKIP_PARTS.intersection(f.parts) or rel.startswith(SKIP_PREFIXES):
                continue
            b, a = suppressions(f, rel)
            base += b
            allow += a
    return base, allow


def allow_problems(allow: Counter[tuple[str, str]]) -> list[str]:
    """İzin listesi: yalnızca tavanı olan kural grubunda, tavan içinde, izinli dosyada (ADR-094 eki)."""
    problems = []
    used: Counter[frozenset[str]] = Counter()
    for (rel, item), count in sorted(allow.items()):
        code = item.rsplit("[", 1)[1].rstrip("]")
        group = next((g for g in ALLOW_CEILINGS if code in g), None)
        if group is None:
            problems.append(f"{rel} :: {item}: bu kural için izin listesi yok (ADR-094 eki)")
            continue
        files = ALLOW_CEILINGS[group][1]
        if files is not None and rel not in files:
            problems.append(f"{rel} :: {item}: izinli dosya değil")
        used[group] += count
    problems += [f"{sorted(g)}: {n} > tavan {ALLOW_CEILINGS[g][0]}" for g, n in used.items()
                 if n > ALLOW_CEILINGS[g][0]]
    return problems


def config_problems(pyproject: dict) -> list[str]:
    """`per-file-ignores`'ta seçili kodlar yalnızca `"tests/**"` girdisinde; `ignore`'da hiç yok."""
    lint = pyproject.get("tool", {}).get("ruff", {}).get("lint", {})
    ruff = pyproject.get("tool", {}).get("ruff", {})
    problems = [f"ignore: {s}" for key in ("ignore", "extend-ignore") for section in (ruff, lint)
                for s in section.get(key, []) if _covers(s)]
    for key in ("per-file-ignores", "extend-per-file-ignores"):
        for section in (ruff, lint):
            for pattern, selectors in section.get(key, {}).items():
                covered = frozenset(s for s in selectors if _covers(s))
                if covered and (pattern, covered) != TESTS_IGNORE:
                    problems.append(f"{key} {pattern!r}: {sorted(covered)}")
    return problems


@cache
def repo_scan() -> tuple[Counter[tuple[str, str]], Counter[tuple[str, str]]]:
    return scan(REPO)


def test_ruff_suppressions_equal_the_baseline():
    base, _ = repo_scan()
    assert_baseline("ruff_noqa", base)


def test_ruff_allow_list_stays_within_ceilings():
    _, allow = repo_scan()
    assert allow_problems(allow) == []


def test_ruff_config_has_no_other_ignore_for_selected_codes():
    assert config_problems(tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))) == []


def nested_ruff_configs(root: Path) -> list[str]:
    """`ruff check .` alt dizindeki yapılandırmayı kullanır ve `select`'i daraltabilir: kökten başka ruff
    yapılandırması (`ruff.toml`, `.ruff.toml`, `[tool.ruff]`'lı `pyproject.toml`) yok."""
    found = []
    for f in sorted(root.rglob("*.toml")):
        rel = f.relative_to(root)
        if SKIP_PARTS.intersection(f.parts) or rel == Path("pyproject.toml"):
            continue
        if f.name in ("ruff.toml", ".ruff.toml") or (
                f.name == "pyproject.toml" and "ruff" in tomllib.loads(f.read_text(encoding="utf-8")).get("tool", {})):
            found.append(rel.as_posix())
    return found


def test_backend_has_a_single_ruff_config():
    assert nested_ruff_configs(BACKEND) == []


# --- Kırmızı örnekler (geçici dizinde) ------------------------------------------------------------------------------

def test_every_suppression_form_is_counted(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text(
        "# ruff: noqa: N999\n"
        "x = 1  # noqa\n"
        "def f(a: bool):  # noqa: FBT001, E501 başka gerekçe\n"
        "    return a == 7  # ruff: ignore[magic-value-comparison]\n"
        "class C:\n"
        "    def g(self):\n"
        "        # ruff: disable[PLR2004]\n"
        "        s = '# noqa: C901'\n"
        "        return 3  # noqa: F401\n"
        "# ruff: file-ignore[global-statement]\n")
    base, allow = scan(tmp_path, roots=("pkg",))
    assert base == Counter({("pkg/a.py", item): 1 for item in (
        "<file> [N999]", "<module> [*]", "f [FBT001]", "f [PLR2004]", "C.g [PLR2004]", "<file> [PLW0603]")})
    assert allow == Counter()


def test_allow_label_is_counted_apart_and_capped(tmp_path):
    (tmp_path / "pkg").mkdir()
    lines = [f"def f{i}(a: bool):  # noqa: FBT001 izin (ADR-094): LangChain geri çağırma imzası\n    pass\n"
             for i in range(11)]
    (tmp_path / "pkg" / "a.py").write_text("".join(lines) + "x = 1  # noqa: PLR2004 izin (ADR-094): gerekçe\n"
                                           "def g():  # noqa: C901 izin (ADR-094): tek geçişli tarayıcı\n    pass\n")
    base, allow = scan(tmp_path, roots=("pkg",))
    assert base == Counter()
    assert sum(allow.values()) == 13
    problems = allow_problems(allow)
    assert any("PLR2004" in p and "izin listesi yok" in p for p in problems)
    assert any("C901" in p and "izinli dosya değil" in p for p in problems)
    assert any("11 > tavan 10" in p for p in problems)


def test_unlabelled_allow_is_a_baseline_entry(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text("def f(a: bool):  # noqa: FBT001 izin: gerekçesiz\n    pass\n")
    base, allow = scan(tmp_path, roots=("pkg",))
    assert base == Counter({("pkg/a.py", "f [FBT001]"): 1}) and allow == Counter()


@pytest.mark.parametrize(("config", "expected"), [
    ({"tool": {"ruff": {"lint": {"per-file-ignores": {"tests/**": ["E501", "PLR2004", "FBT"]}}}}}, []),
    ({"tool": {"ruff": {"lint": {"per-file-ignores": {"tests/**": ["E501", "PLR2004", "FBT", "C901"]}}}}},
     ["per-file-ignores 'tests/**': ['C901', 'FBT', 'PLR2004']"]),
    ({"tool": {"ruff": {"lint": {"per-file-ignores": {"modules/**": ["magic-value-comparison"]}}}}},
     ["per-file-ignores 'modules/**': ['magic-value-comparison']"]),
    ({"tool": {"ruff": {"lint": {"ignore": ["B008", "N"]}}}}, ["ignore: N"]),
])
def test_config_rule_catches_other_ignores(config, expected):
    assert config_problems(config) == expected


def test_nested_ruff_config_is_red(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[tool.ruff]\n")
    for rel, body in {"a/ruff.toml": "", "b/.ruff.toml": "", "c/pyproject.toml": "[tool.ruff.lint]\nselect = ['E']\n",
                      "d/pyproject.toml": "[project]\nname = 'x'\n"}.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(body)
    assert nested_ruff_configs(tmp_path) == ["a/ruff.toml", "b/.ruff.toml", "c/pyproject.toml"]
