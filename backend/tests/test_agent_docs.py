"""Ajan ve skill belgelerinin eskime koruması (ANAYASA §11, ADR-098; plan `docs/planlar/AS.md` adım 7).

Denetlenen: `.claude/agents/*.md` ve `.claude/skills/*/SKILL.md`. Her kural ayrı testtir, tabanı yoktur (bugün ihlal
yok); her kural geçici dizinde ihlalli bir örnekle kırmızıyı da ölçer (ADR-094 deseni).

1. Yol: ters tırnaklı, kök önekli dize var olan bir yoldur (`{a,b}` açılır; `<…>`, `*`, URL ve noktalı ad atlanır).
2. Örnek çapası: (A) ters tırnaklı yol + alıntı çiti — çitten önceki son dosya yolu çapadır, alıntının ilk boş olmayan
   satırı (kırpılmış) o dosyada tam bir kez geçer; (B) `yol::Sembol` / `yol::Sınıf.yöntem` Python'da AST ile,
   TypeScript'te dışa aktarılan adla bulunur. `text yanlış` etiketli ya da `<!-- yanlış -->` işaretli çit denetim dışı.
3. Noktalı yardımcı adı: `hisar_core.x.Y` importlib + hasattr ile çözülür.
4. İçe aktarma: kod çitindeki üst ad stdlib, depo içi paket ya da bağımlılık (kurulu olmayan kilitler PEP 503 + önek).
5. Kapı komutları: `npm run X` / `make X` var; `ci.yml`'deki her kapı adımı aracı ve hedefiyle gates skill'lerinde.
6. Sahiplik matrisi (`team-workflow`): zorunlu girdileri kapsar (en özgül yol kazanır), aynı yolun iki sahibi yok,
   sahipler `.claude/agents/`'ta ve §11 tablosunda.
7. Önyükleme: `skills:` listesindeki her skill var; `team-workflow` her ajanda.
8. Kırık atıf: depo genelinde `.claude/skills/<ad>` atfı var olan skill'i gösterir (tarihçe dizinleri hariç).
"""
from __future__ import annotations

import ast
import importlib
import itertools
import json
import posixpath
import re
import subprocess
import sys
import textwrap
import tomllib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from fnmatch import fnmatchcase
from importlib.metadata import packages_distributions
from pathlib import Path
from typing import cast

import yaml

ROOT = Path(__file__).resolve().parents[2]
PREFIXES = ("backend/", "frontend/", "infra/", "docs/", "evals/", "catalog/", "tools/", ".github/", ".claude/")
SPAN = re.compile(r"`([^`\n]+)`")
BRACES = re.compile(r"\{([^{}]*)\}")
WRONG_MARK = "<!-- yanlış -->"
# Çapa istemeyen çitler (biçim A, kapalı liste): `bash` komut bloğu (ör. gates skill'lerindeki kapı komutları; kural
# 5'te ayrıca denetlenir), `text` şablon. Etiketsiz dahil öteki her çit alıntıdır ve çapa ister.
COMMAND_LANGS = frozenset({"text", "bash"})
PY_LANGS = frozenset({"python", "py"})
TS_LANGS = frozenset({"ts", "tsx", "js", "jsx"})
DOTTED_HELPER = re.compile(r"hisar_core(?:\.[A-Za-z_][A-Za-z0-9_]*)+")
PY_FROM = re.compile(r"^\s*from\s+([\w.]+)\s+import\b")
PY_IMPORT = re.compile(r"^\s*import\s+(.+)$")
# `import … from "x"` / `export … from "x"` (çok satırlı), `import "x"`, `import("x")`
TS_IMPORT = re.compile(r"""^\s*(?:import|export)\b[^;'"]*?\bfrom\s*["']([^"']+)["']"""
                       r"""|^\s*import\s*["']([^"']+)["']|\bimport\(\s*["']([^"']+)["']\s*\)""", re.M)
NPM_RUN = re.compile(r"\bnpm run ([A-Za-z0-9:_-]+)")
MAKE = re.compile(r"\bmake ([a-z][a-z0-9-]*)")
GATE_TOOL = re.compile(r"\b(pytest|ruff|pyright|tsc|vitest|eslint|prettier|tl_approval\.py|pip-audit|npm audit)\b")
# Kurulum komutları kapı adımı değildir (plan adım 7): bağımlılık kurar, denetlemez
SETUP = re.compile(r"^(?:uv sync|npm ci|npm install)\b")
GATE_SKILLS = ("backend-gates", "frontend-gates")
SKILL_REF = re.compile(r"\.claude/skills/([A-Za-z0-9_-]+)")
# Tarihçe dizinleri: değişmez kayıtlar, eski skill adlarını taşıyabilir (sürüm 4 kaydı şart 1)
HISTORY = ("docs/denetim/", "docs/planlar/", "docs/adr/", "evals/reports/")
# Kurulu olmayan kilitler (backend CI ortamında kurulu değil): içe aktarma adı bu kilitlerin bağımlılık adıyla eşlenir
UNINSTALLED_LOCKS = ("infra/voice-agent/pyproject.toml", "infra/watermark/pyproject.toml")
# PEP 503 ya da ilk `-`'ye kadar önekle bulunamayan içe aktarma adı → dağıtım adı (her girdi gerekçeli). Bugün boş:
# voice-agent ve watermark bağımlılıkları (`pipecat-ai` → `pipecat`, `sherpa-onnx` → `sherpa_onnx`, `audioseal`,
# `torch`, `numpy`, `scipy`, `soundfile`, `fastapi`, `uvicorn`, `httpx`, `redis`) kuralla eşleşir.
UNINSTALLED_IMPORT_NAMES: dict[str, str] = {}
# Depo içi Python kökleri: üst düzey paket ve modül adları buradan
PY_ROOTS = ("backend", "infra/voice-agent", "infra/watermark", "evals")
TEAM_WORKFLOW = "team-workflow"
MATRIX_HEADING = "## Sahiplik matrisi"
RULE_OWNED = "**Kuralla belirlenen sahip:**"
NON_AGENT = "**Ajan dışı:**"
# Matrisin kapsaması gereken girdiler (plan adım 7); `*` takip edilen çocuklara açılır. `apps/portal_api` ve
# `apps/ops_api` dizin düzeyinde sahipsiz olduğundan dosya düzeyine iner (kapsama özyinelemeli).
REQUIRED = ("backend/modules/*", "backend/apps/*", "infra/*", "catalog/*", "evals/", "frontend/", "frontend/e2e/",
            "backend/migrations", "backend/tests", "backend/scripts", "tools/", ".github/")
OWNER_NAME = re.compile(r"[a-z]+(?:-[a-z]+)*")
# İhlalli örneklerdeki sahte skill yolu parçalı kurulur: bu dosya izlenir, kural 8 kendi metnini de tarar
SAMPLE_SKILL = ".claude/skills/" + "s" + "/SKILL.md"


# --- Ortak ayrıştırma -------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Fence:
    line: int                  # açılış satırı (1 tabanlı)
    lang: str
    exempt: bool
    body: tuple[str, ...]
    anchor: str | None         # çitten önceki son var olan dosya yolu (biçim A)


@dataclass(frozen=True)
class Doc:
    rel: str
    prose: tuple[tuple[int, str], ...]   # çit dışı satırlar (satır no, metin)
    fences: tuple[Fence, ...]
    text: str


def doc_files(root: Path) -> list[Path]:
    return sorted([*(root / ".claude" / "agents").glob("*.md"), *(root / ".claude" / "skills").glob("*/SKILL.md")])


def expand(s: str) -> list[str]:
    m = BRACES.search(s)
    if m is None:
        return [s]
    head, tail = s[:m.start()], s[m.end():]
    return list(itertools.chain.from_iterable(expand(head + part + tail) for part in m.group(1).split(",")))


def split_symbol(token: str) -> tuple[str, str | None]:
    path, sep, symbol = token.partition("::")
    return path, (symbol if sep else None)


def is_path_token(token: str) -> bool:
    return token.startswith(PREFIXES) and "<" not in token and "*" not in token


def anchor_file(root: Path, token: str) -> str | None:
    path, _ = split_symbol(token)
    if not is_path_token(path) or "{" in path:
        return None
    return path if (root / path).is_file() else None


def parse(root: Path, path: Path) -> Doc:
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    prose: list[tuple[int, str]] = []
    fences: list[Fence] = []
    last_file: str | None = None
    previous = ""
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith("```"):
            info = line.lstrip()[3:].strip().split()
            end = next((j for j in range(i + 1, len(lines)) if lines[j].lstrip().startswith("```")), len(lines))
            fences.append(Fence(i + 1, info[0] if info else "", "yanlış" in info[1:] or previous == WRONG_MARK,
                                tuple(lines[i + 1:end]), last_file))
            i, previous = end + 1, ""
            continue
        prose.append((i + 1, line))
        for token in SPAN.findall(line):
            found = anchor_file(root, token)
            if found is not None:
                last_file = found
        if line.strip():
            previous = line.strip()
        i += 1
    return Doc(path.relative_to(root).as_posix(), tuple(prose), tuple(fences), text)


def docs(root: Path) -> list[Doc]:
    return [parse(root, p) for p in doc_files(root)]


def spans(doc: Doc) -> Iterator[tuple[int, str]]:
    for no, line in doc.prose:
        for token in SPAN.findall(line):
            yield no, token


def tracked(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, text=True, check=True)
    return [f for f in out.stdout.split("\0") if f]


def known_paths(files: list[str]) -> set[str]:
    """İzlenen dosyalar ve onların bütün üst dizinleri (CI çalışma kopyasıyla aynı küme)."""
    known = set(files)
    for f in files:
        known.update(p.as_posix() for p in Path(f).parents if p.as_posix() != ".")
    return known


# --- 1. Yol -----------------------------------------------------------------------------------------------------------

# İzlenmeyen ama belgede adıyla anılması gereken yerel dosyalar (her girdi gerekçeli)
LOCAL_ONLY = {
    "infra/.env": "make init üretir, sır taşır (.gitignore); belgeler 'taranmaz, yazdırılmaz' diye adıyla anar",
}


def missing_paths(root: Path, files: list[str]) -> list[str]:
    known = known_paths(files)
    bad: list[str] = []
    for doc in docs(root):
        for no, token in spans(doc):
            path, _ = split_symbol(token)
            if not is_path_token(path):
                continue
            for p in expand(path):
                q = p.rstrip("/")
                if q not in known and q not in LOCAL_ONLY:
                    bad.append(f"{doc.rel}:{no}: yol yok: {p}")
    return bad


def test_paths_exist() -> None:
    assert missing_paths(ROOT, tracked(ROOT)) == []


def _write(root: Path, files: dict[str, str]) -> Path:
    for rel, body in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(body, encoding="utf-8")
    return root


def test_paths_catches_missing(tmp_path: Path) -> None:
    root = _write(tmp_path, {
        "backend/a.py": "x = 1\n",
        "backend/local.py": "x = 1\n",                    # diskte var ama izlenmiyor
        ".claude/agents/x.md": ("`backend/{a,b}.py`, `backend/<m>/x.py`, `backend/*.py`, `/v1/runs`, "
                                "`hisar_core.x.Y`, `https://example.org`, `infra/.env`, `infra/.envx`, "
                                "`backend/local.py`, `backend/`\n"),
    })
    assert missing_paths(root, ["backend/a.py", ".claude/agents/x.md"]) == [
        ".claude/agents/x.md:1: yol yok: backend/b.py",
        ".claude/agents/x.md:1: yol yok: infra/.envx",
        ".claude/agents/x.md:1: yol yok: backend/local.py",
    ]


# --- 2. Örnek çapası --------------------------------------------------------------------------------------------------

def py_symbol(path: Path, symbol: str) -> bool:
    body: list[ast.stmt] = ast.parse(path.read_text(encoding="utf-8")).body
    for part in symbol.split("."):
        found: ast.stmt | None = None
        for node in body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) and node.name == part:
                found = node
            targets: list[ast.expr] = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, ast.AnnAssign):
                targets = [node.target]
            if any(isinstance(t, ast.Name) and t.id == part for t in targets):
                found = node
        if found is None:
            return False
        body = found.body if isinstance(found, ast.ClassDef) else []
    return True


def ts_symbol(path: Path, symbol: str) -> bool:
    text, name = path.read_text(encoding="utf-8"), re.escape(symbol)
    declared = rf"export\s+(?:default\s+)?(?:declare\s+)?(?:async\s+)?" \
               rf"(?:function\*?|const|let|var|class|type|interface|enum)\s+{name}\b"
    listed = {item.split(" as ")[-1].strip().removeprefix("type ").strip()
              for block in re.findall(r"export\s+(?:type\s+)?\{([^}]*)\}", text) for item in block.split(",")}
    return re.search(declared, text) is not None or symbol in listed


def broken_anchors(root: Path) -> list[str]:
    bad: list[str] = []
    for doc in docs(root):
        for fence in doc.fences:
            if fence.exempt or fence.lang in COMMAND_LANGS:
                continue
            first = next((line.strip() for line in fence.body if line.strip()), None)
            if fence.anchor is None or first is None:
                bad.append(f"{doc.rel}:{fence.line}: çapasız örnek çiti")
                continue
            n = (root / fence.anchor).read_text(encoding="utf-8").count(first)
            if n != 1:
                bad.append(f"{doc.rel}:{fence.line}: {fence.anchor} içinde {n} kez: {first[:80]}")
        for no, token in spans(doc):
            path, symbol = split_symbol(token)
            if symbol is None or not is_path_token(path):
                continue
            for p in expand(path):
                if (root / p).is_file() and not has_symbol(root / p, symbol):   # olmayan yol kural 1'de
                    bad.append(f"{doc.rel}:{no}: sembol yok: {p}::{symbol}")
    return bad


def has_symbol(target: Path, symbol: str) -> bool:
    if target.suffix == ".py":
        return py_symbol(target, symbol)
    if target.suffix in {".ts", ".tsx"}:
        return ts_symbol(target, symbol)
    return False


def test_example_anchors_resolve() -> None:
    assert broken_anchors(ROOT) == []


def test_anchors_catch_drift(tmp_path: Path) -> None:
    root = _write(tmp_path, {
        "backend/m.py": "class A:\n    def run(self):\n        x = 1\n        x = 1\nLIMIT = 3\n",
        "frontend/src/a.ts": "export function useThing() {}\nconst hidden = 1\nexport { hidden as other }\n",
        "docs/p.md": "| İstek | Madde |\n",
        "backend/n.py": "y = 1\n",
        ".claude/agents/x.md": "\n".join([
            "`backend/m.py`:", "```python", "    def run(self):", "```",       # tekil: geçer
            "```python", "        x = 1", "```",                                  # iki kez
            "```python", "def gone():", "```",                                    # hiç
            "`docs/p.md`:", "```markdown", "| İstek | Madde |", "```",            # Markdown çapa: geçer
            "```text yanlış", "def gone():", "```",                               # yanlış örnek: denetim dışı
            WRONG_MARK, "```python", "def gone():", "```",                        # işaretli: denetim dışı
            "`backend/m.py::A.run`, `backend/m.py::LIMIT`, `backend/m.py::A.stop`, `backend/m.py::run`",
            "`frontend/src/a.ts::useThing`, `frontend/src/a.ts::hidden`",
            "```", "zzz absent", "```",                                           # etiketsiz: çapa ister
            "`backend/{m,n}.py::LIMIT`",                                          # sembol her açılımda
        ]) + "\n",
        SAMPLE_SKILL: "```python\nimport os\n```\n",               # yolu olmayan çit
    })
    assert broken_anchors(root) == [
        ".claude/agents/x.md:5: backend/m.py içinde 2 kez: x = 1",
        ".claude/agents/x.md:8: backend/m.py içinde 0 kez: def gone():",
        ".claude/agents/x.md:24: frontend/src/a.ts içinde 0 kez: zzz absent",
        ".claude/agents/x.md:22: sembol yok: backend/m.py::A.stop",
        ".claude/agents/x.md:22: sembol yok: backend/m.py::run",
        ".claude/agents/x.md:23: sembol yok: frontend/src/a.ts::hidden",
        ".claude/agents/x.md:27: sembol yok: backend/n.py::LIMIT",
        f"{SAMPLE_SKILL}:1: çapasız örnek çiti",
    ]


# --- 3. Noktalı yardımcı adı ------------------------------------------------------------------------------------------

def resolves(dotted: str) -> bool:
    parts = dotted.split(".")
    for k in range(len(parts), 0, -1):
        try:
            obj: object = importlib.import_module(".".join(parts[:k]))
        except ImportError:
            continue
        for attr in parts[k:]:
            if not hasattr(obj, attr):
                return False
            obj = getattr(obj, attr)
        return True
    return False


def broken_helpers(root: Path) -> list[str]:
    return [f"{doc.rel}:{no}: çözülmeyen ad: {token}" for doc in docs(root) for no, token in spans(doc)
            if DOTTED_HELPER.fullmatch(token) and not resolves(token)]


def test_dotted_helpers_resolve() -> None:
    assert broken_helpers(ROOT) == []


def test_dotted_helpers_catch_missing(tmp_path: Path) -> None:
    root = _write(tmp_path, {SAMPLE_SKILL: (
        "`hisar_core.errors.AppError`, `hisar_core.errors.NoSuchThing`, `hisar_core.nosuchmodule.X`\n")})
    assert broken_helpers(root) == [
        f"{SAMPLE_SKILL}:1: çözülmeyen ad: hisar_core.errors.NoSuchThing",
        f"{SAMPLE_SKILL}:1: çözülmeyen ad: hisar_core.nosuchmodule.X",
    ]


# --- 4. İçe aktarma ---------------------------------------------------------------------------------------------------

def pep503(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def requirement_names(specs: Iterable[str]) -> set[str]:
    return {pep503(m.group(0)) for s in specs if (m := re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", s.strip()))}


def declared(pyproject: Path) -> set[str]:
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    groups: dict[str, list[str]] = data.get("dependency-groups", {})
    return requirement_names([*data.get("project", {}).get("dependencies", []), *itertools.chain(*groups.values())])


@dataclass(frozen=True)
class Allowed:
    """İzin verilen içe aktarma adları; kök başına bir kez kurulur."""
    python: frozenset[str]          # stdlib, depo içi ve backend'de kurulu bağımlılıkların içe aktarma adları
    uninstalled: frozenset[str]     # kurulu olmayan kilitlerin PEP 503 dağıtım adları
    npm: frozenset[str]

    @classmethod
    def of(cls, root: Path, files: list[str]) -> Allowed:
        backend = declared(root / "backend" / "pyproject.toml")
        installed = {name for name, dists in packages_distributions().items()
                     if any(pep503(d) in backend for d in dists)}
        uninstalled: set[str] = set()
        for lock in UNINSTALLED_LOCKS:
            if (root / lock).is_file():
                uninstalled |= declared(root / lock)
        data = json.loads((root / "frontend" / "package.json").read_text(encoding="utf-8"))
        npm = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        return cls(frozenset({*sys.stdlib_module_names, *local_python(files), *installed}), frozenset(uninstalled),
                   frozenset(npm))

    def python_ok(self, name: str) -> bool:
        if name in self.python:
            return True
        wanted = pep503(name)
        if any(dist == wanted or dist.split("-")[0] == wanted for dist in self.uninstalled):
            return True
        return name in UNINSTALLED_IMPORT_NAMES and pep503(UNINSTALLED_IMPORT_NAMES[name]) in self.uninstalled

    def ts_ok(self, spec: str) -> bool:
        if spec.startswith(("@/", ".", "node:")):
            return True
        package = "/".join(spec.split("/")[:2]) if spec.startswith("@") else spec.split("/")[0]
        return package in self.npm


def local_python(files: list[str]) -> set[str]:
    """İzlenen dosyalardan depo içi üst düzey paket ve modül adları."""
    names = {"evals"}
    for f in files:
        for base in PY_ROOTS:
            if f.startswith(base + "/") and f.endswith(".py"):
                names.add(f[len(base) + 1:].split("/")[0].removesuffix(".py"))
    return names


def python_imports(body: tuple[str, ...]) -> Iterator[tuple[int, str]]:
    """(çit içi satır, üst ad); `ast` ile, alıntı ayrıştırılamazsa satır satır regex'le."""
    try:
        tree = ast.parse(textwrap.dedent("\n".join(body)))
    except SyntaxError:
        tree = None
    if tree is not None:
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                yield from ((node.lineno, a.name.split(".")[0]) for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                yield node.lineno, node.module.split(".")[0]
        return
    for no, line in enumerate(body, 1):
        if m := PY_FROM.match(line):
            if not m.group(1).startswith("."):
                yield no, m.group(1).split(".")[0]
        elif m := PY_IMPORT.match(line):
            yield from ((no, part.split()[0].split(".")[0]) for part in m.group(1).split(",") if part.split())


def ts_imports(body: tuple[str, ...]) -> Iterator[tuple[int, str]]:
    """(çit içi satır, belirteç); birleşik metinde, çok satırlı `import {…} from` ve `import("x")` dahil."""
    text = "\n".join(body)
    for m in TS_IMPORT.finditer(text):
        group = next(g for g in (1, 2, 3) if m.group(g) is not None)
        yield text.count("\n", 0, m.start(group)) + 1, m.group(group)


def unknown_imports(root: Path, files: list[str]) -> list[str]:
    allowed = Allowed.of(root, files)
    bad: list[str] = []
    for doc in docs(root):
        for fence in (f for f in doc.fences if not f.exempt):
            if fence.lang in PY_LANGS:
                found = [(no, n) for no, n in python_imports(fence.body) if not allowed.python_ok(n)]
            elif fence.lang in TS_LANGS:
                found = [(no, s) for no, s in ts_imports(fence.body) if not allowed.ts_ok(s)]
            else:
                continue
            bad += [f"{doc.rel}:{fence.line + no}: bilinmeyen içe aktarma: {n}" for no, n in found]
    return bad


def test_fence_imports_are_known() -> None:
    assert unknown_imports(ROOT, tracked(ROOT)) == []


def test_imports_catch_unknown(tmp_path: Path) -> None:
    root = _write(tmp_path, {
        "backend/pyproject.toml": '[project]\ndependencies = ["PyYAML>=6"]\n[dependency-groups]\ndev = ["pytest"]\n',
        "infra/voice-agent/pyproject.toml": '[project]\ndependencies = ["pipecat-ai[websocket]==1", "sherpa-onnx"]\n',
        "infra/watermark/pyproject.toml": '[project]\ndependencies = ["audioseal==0.2.0"]\n',
        "frontend/package.json": '{"dependencies": {"react": "1", "@tanstack/react-query": "1"}}\n',
        ".claude/agents/x.md": "\n".join([
            "```python", "import os, yaml", "from hisar_core.errors import AppError", "from . import sibling",
            "import pytest", "from pipecat.frames import Frame", "import sherpa_onnx", "from audioseal import A",
            "import os as o, leftpadlib", "from torch import nn", "```",
            "```python", "    def f():", "        import leftpad2", "  broken(", "```",          # ayrıştırılamaz
            "```tsx", "import {", "  useQuery,", '} from "@tanstack/react-query"',
            'import { api } from "@/lib/api-client"', 'import x from "./x"', 'import React from "react"',
            'import {', '  z,', '} from "zod"', 'const m = await import("left-pad")', 'import "side-effect-pkg"',
            "```",
            "```text yanlış", "import leftpadlib", "```",
        ]) + "\n",
    })
    files = ["backend/hisar_core/__init__.py", "backend/pyproject.toml"]
    assert unknown_imports(root, files) == [
        ".claude/agents/x.md:9: bilinmeyen içe aktarma: leftpadlib",
        ".claude/agents/x.md:10: bilinmeyen içe aktarma: torch",          # torch watermark kilidinde değil (örnekte)
        ".claude/agents/x.md:14: bilinmeyen içe aktarma: leftpad2",       # ayrıştırılamayan çitte regex'le
        ".claude/agents/x.md:26: bilinmeyen içe aktarma: zod",
        ".claude/agents/x.md:27: bilinmeyen içe aktarma: left-pad",
        ".claude/agents/x.md:28: bilinmeyen içe aktarma: side-effect-pkg",
    ]


# --- 5. Kapı komutları ------------------------------------------------------------------------------------------------

def missing_commands(root: Path) -> list[str]:
    scripts: dict[str, str] = json.loads((root / "frontend" / "package.json").read_text(encoding="utf-8"))["scripts"]
    makefile = (root / "infra" / "Makefile").read_text(encoding="utf-8")
    bad: list[str] = []
    for doc in docs(root):
        for no, line in enumerate(doc.text.split("\n"), 1):
            bad += [f"{doc.rel}:{no}: npm run {s} yok" for s in NPM_RUN.findall(line) if s not in scripts]
            bad += [f"{doc.rel}:{no}: make {t} yok" for t in MAKE.findall(line)
                    if not re.search(rf"^{re.escape(t)}:", makefile, re.M)]
    return bad


def test_npm_and_make_commands_exist() -> None:
    assert missing_commands(ROOT) == []


def test_commands_catch_missing(tmp_path: Path) -> None:
    root = _write(tmp_path, {
        "frontend/package.json": '{"scripts": {"lint": "eslint ."}}\n',
        "infra/Makefile": "up: check-env ## Çekirdek\n\t@true\n",
        SAMPLE_SKILL: "`npm run lint`, `npm run gone`\n\n```bash\nmake up && make gone\n```\n",
    })
    assert missing_commands(root) == [
        f"{SAMPLE_SKILL}:1: npm run gone yok",
        f"{SAMPLE_SKILL}:4: make gone yok",
    ]


def _normalize(command: str) -> str:
    return " ".join(t for t in command.split() if not t.startswith(('"$', "$")))


def _commands(text: str) -> Iterator[str]:
    for line in text.split("\n"):
        if line.lstrip().startswith("#"):
            continue
        for part in line.split("&&"):
            command = _normalize(part.split(" #")[0])
            if command:
                yield command


def located(text: str) -> Iterator[tuple[str, str]]:
    """(dizin, komut): her komut çitte kendinden önceki son `cd`'nin dizininde; çit depo kökünde başlar."""
    where = "."
    for command in _commands(text):
        words = command.split()
        if words[0] == "cd" and len(words) > 1:
            where = posixpath.normpath(posixpath.join(where, words[1]))
        else:
            yield where, command


def gate_steps(root: Path) -> list[tuple[str | None, str]]:
    """(çalışma dizini, komut): `run:` satırında kapı aracını çağıran komutlar; kurulum adımları dışarıda."""
    scripts: dict[str, str] = json.loads((root / "frontend" / "package.json").read_text(encoding="utf-8"))["scripts"]
    ci = yaml.safe_load((root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    out: list[tuple[str | None, str]] = []
    for job in ci["jobs"].values():
        default = job.get("defaults", {}).get("run", {}).get("working-directory")
        for step in job.get("steps", []):
            if "run" not in step:
                continue
            for command in _commands(step["run"]):
                script = m.group(1) if (m := NPM_RUN.search(command)) else None
                if SETUP.match(command):
                    continue
                if GATE_TOOL.search(command) or (script and GATE_TOOL.search(scripts.get(script, ""))):
                    out.append((step.get("working-directory", default), command))
    return out


def ungated_steps(root: Path) -> list[str]:
    documented: list[tuple[str, list[str]]] = []
    for name in GATE_SKILLS:
        for fence in parse(root, root / ".claude" / "skills" / name / "SKILL.md").fences:
            documented += [(where, command.split()) for where, command in located("\n".join(fence.body))]
    bad: list[str] = []
    for workdir, command in gate_steps(root):
        where, words = posixpath.normpath(workdir or "."), command.split()
        # Birebir eşit ya da CI jetonları skill komutunun tam-jeton öneki (ör. tl_approval.py'nin CI değişkenleri)
        if not any(d == where and w[:len(words)] == words for d, w in documented):
            bad.append(f"ci.yml: kapı adımı gates skill'lerinde yok: [{workdir or '.'}] {command}")
    return bad


def test_ci_gate_steps_are_in_gates_skills() -> None:
    assert gate_steps(ROOT), "ci.yml'de kapı adımı bulunamadı (ayrıştırma bozuk)"
    assert ungated_steps(ROOT) == []


def test_gate_steps_catch_missing(tmp_path: Path) -> None:
    ci = """
jobs:
  backend:
    defaults: {run: {working-directory: backend}}
    steps:
      - uses: actions/checkout@x
      - run: uv sync --frozen
      - run: npm ci --prefix ../tools/pyright --no-audit --no-fund
      - run: uv run --frozen ruff check . && uv run --frozen ruff check ../newdir
      - run: uv run --frozen ruff check ../evals
      - run: uv run --frozen pytest -q
  services:
    steps:
      - working-directory: infra/voice-agent
        run: uv sync --frozen && uv run --frozen ruff check . && uv run --frozen pytest -q
  approval:
    steps:
      - run: python3 .github/scripts/tl_approval.py "$BASE" "$HEAD"
  frontend:
    defaults: {run: {working-directory: frontend}}
    steps:
      - run: npm ci --no-audit --no-fund
      - run: npm run lint
"""
    backend_gates = "\n".join([
        "```bash", "cd backend", "uv run --frozen ruff check .   # yorum", "uv run --frozen ruff check ../evalsx",
        "uv run --frozen pytest -q", "cd ../infra/voice-agent && uv sync --frozen",   # voice-agent kapısı yazılmamış
        "cd ../.. && python3 .github/scripts/tl_approval.py origin/main HEAD", "```"])
    root = _write(tmp_path, {
        ".github/workflows/ci.yml": ci,
        "frontend/package.json": '{"scripts": {"lint": "eslint ."}}\n',
        ".claude/skills/backend-gates/SKILL.md": backend_gates + "\n",
        ".claude/skills/frontend-gates/SKILL.md": "```bash\nnpm run lint\n```\n",
    })
    assert ungated_steps(root) == [
        "ci.yml: kapı adımı gates skill'lerinde yok: [backend] uv run --frozen ruff check ../newdir",
        "ci.yml: kapı adımı gates skill'lerinde yok: [backend] uv run --frozen ruff check ../evals",  # jeton eşit değil
        "ci.yml: kapı adımı gates skill'lerinde yok: [infra/voice-agent] uv run --frozen ruff check .",
        "ci.yml: kapı adımı gates skill'lerinde yok: [infra/voice-agent] uv run --frozen pytest -q",
        "ci.yml: kapı adımı gates skill'lerinde yok: [frontend] npm run lint",               # cd frontend yok
    ]


# --- 6. Sahiplik matrisi ----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Entry:
    pattern: str               # `<…>` → `*`; dizin sonu `/` atılır
    owner: str
    where: str


def _pattern(token: str) -> str:
    return re.sub(r"<[^>]*>", "*", token).rstrip("/")


def _owned_paths(cell: str, base: str | None) -> list[str]:
    tokens = SPAN.findall(cell)
    first = next((t for t in tokens if t.startswith(PREFIXES)), None)
    out: list[str] = []
    for token in tokens:
        if token.startswith(PREFIXES):
            out += expand(token)
        elif base == "cell" and first is not None:     # "kök `test_*.py`": hücrenin ilk yolunun dizinine göre
            out += [f"{Path(expand(first)[0]).parent.as_posix()}/{t}" for t in expand(token)]
        elif base == "root":
            out += expand(token)
    return [_pattern(p) for p in out]


def matrix(text: str) -> tuple[list[Entry], list[str]]:
    """team-workflow matrisi: tablo satırları ve kural / ajan dışı paragrafları; (girdiler, biçim hataları)."""
    section = text.split(MATRIX_HEADING, 1)[1].split("\n## ", 1)[0]
    entries: list[Entry] = []
    errors: list[str] = []
    paragraphs = section.split("\n\n")
    for para in paragraphs:
        flat = " ".join(para.split("\n"))
        if para.lstrip().startswith("|"):
            for row in para.strip().split("\n"):
                cells = [c.strip() for c in row.strip().strip("|").split("|")]
                if len(cells) < 2 or cells[0] == "Yol" or set(cells[0]) <= {"-", ":"}:
                    continue
                owner = cells[1].strip("`")
                if not OWNER_NAME.fullmatch(owner):
                    errors.append(f"sahip sütunu ajan adı değil: {cells[1]!r} ({cells[0]})")
                entries += [Entry(p, owner, cells[0]) for p in _owned_paths(cells[0], "cell")]
        elif flat.startswith((RULE_OWNED, NON_AGENT)):
            label = "kural" if flat.startswith(RULE_OWNED) else "ajan dışı"
            for segment in flat.split(":**", 1)[1].split(";"):
                paths, arrow, rest = segment.partition("→")
                if arrow:
                    owner = f"{label}: {rest.strip().split(',')[0].split('(')[0].strip()}"
                    entries += [Entry(p, owner, segment.strip()) for p in _owned_paths(paths, "root")]
    return entries, errors


def _matches(pattern: str, path: str) -> bool:
    p, x = pattern.split("/"), path.rstrip("/").split("/")
    return len(p) <= len(x) and all(fnmatchcase(a, b) for a, b in zip(x, p, strict=False))


def owner_of(entries: list[Entry], path: str) -> Entry | None:
    """En özgül yol kazanır: daha çok bölümlü, eşitlikte daha az joker içeren desen."""
    hits = [e for e in entries if _matches(e.pattern, path)]
    return max(hits, key=lambda e: (e.pattern.count("/"), -e.pattern.count("*")), default=None)


def uncovered(entries: list[Entry], path: str, files: list[str]) -> list[str]:
    if owner_of(entries, path) is not None:
        return []
    children = sorted({f[len(path) + 1:].split("/")[0] for f in files if f.startswith(path + "/")})
    if not children:
        return [path] if path in files else []      # takip edilmeyen yol kapsam dışı
    return list(itertools.chain.from_iterable(uncovered(entries, f"{path}/{c}", files) for c in children))


def required(files: list[str]) -> list[str]:
    out: list[str] = []
    for item in REQUIRED:
        base = item.rstrip("/").removesuffix("/*")
        if item.endswith("/*"):
            out += sorted({f"{base}/{f[len(base) + 1:].split('/')[0]}" for f in files if f.startswith(base + "/")})
        else:
            out.append(base)
    return out


def section11_names(anayasa: str) -> set[str]:
    section = anayasa.split("## §11 Roller", 1)[1].split("\n## ", 1)[0]
    return {m.group(1) for line in section.split("\n") if line.startswith("|")
            for m in [re.search(r"`([a-z-]+)`", line.split("|")[1])] if m}


def matrix_problems(root: Path, files: list[str]) -> list[str]:
    entries, problems = matrix((root / ".claude" / "skills" / TEAM_WORKFLOW / "SKILL.md").read_text(encoding="utf-8"))
    by_path: dict[str, set[str]] = {}
    for e in entries:
        by_path.setdefault(e.pattern, set()).add(e.owner)
    problems += [f"iki sahip: {p} → {', '.join(sorted(o))}" for p, o in sorted(by_path.items()) if len(o) > 1]
    agents = {p.stem for p in (root / ".claude" / "agents").glob("*.md")}
    roles = section11_names((root / "docs" / "ANAYASA.md").read_text(encoding="utf-8"))
    owners = {e.owner for e in entries if ":" not in e.owner}
    problems += [f"sahip .claude/agents/'ta yok: {o}" for o in sorted(owners - agents)]
    problems += [f"sahip §11 tablosunda yok: {o}" for o in sorted(owners - roles)]
    problems += [f"§11 ile .claude/agents/ farklı: {n}" for n in sorted(roles ^ agents)]
    for path in required(files):
        problems += [f"sahipsiz: {p}" for p in uncovered(entries, path, files)]
    return problems


def test_ownership_matrix() -> None:
    assert matrix_problems(ROOT, tracked(ROOT)) == []


_ANAYASA = "## §11 Roller\n\n| Rol | Tür |\n|---|---|\n| **TL** | İnsan |\n| `a-engineer` | Ajan |\n" \
           "| `b-engineer` | Ajan |\n\n---\n"


def _matrix_root(tmp_path: Path, rows: str) -> Path:
    return _write(tmp_path, {
        "docs/ANAYASA.md": _ANAYASA,
        ".claude/agents/a-engineer.md": "", ".claude/agents/b-engineer.md": "",
        ".claude/skills/team-workflow/SKILL.md": (
            f"# x\n\n{MATRIX_HEADING}\n\n| Yol | Sahip | Danışılan |\n|---|---|---|\n{rows}\n"
            f"{RULE_OWNED} `backend/migrations` → göçü yazan modül sahibi; `backend/tests/modules/<m>` → modül sahibi\n\n"
            f"{NON_AGENT} `docs/ANAYASA.md` → TL onayı\n\n## Akış\n"),
    })


def test_matrix_most_specific_path_wins(tmp_path: Path) -> None:
    rows = ("| `frontend/` | a-engineer | — |\n| `frontend/e2e/` | b-engineer | a-engineer |\n"
            "| `backend/tests/{conftest,baseline}.py`, kök `test_*.py` | b-engineer | — |\n")
    files = ["frontend/src/a.ts", "frontend/e2e/x.spec.ts", "backend/tests/conftest.py", "backend/tests/test_x.py",
             "backend/tests/modules/voice/test_a.py", "backend/migrations/versions/0001.py"]
    entries, _ = matrix((_matrix_root(tmp_path, rows) / ".claude/skills/team-workflow/SKILL.md").read_text(
        encoding="utf-8"))
    assert [getattr(owner_of(entries, f), "owner", None) for f in files] == [
        "a-engineer", "b-engineer", "b-engineer", "b-engineer", "kural: modül sahibi", "kural: göçü yazan modül sahibi"]


def test_matrix_catches_double_owner_unknown_owner_and_gap(tmp_path: Path) -> None:
    # Gerçek çift atama: `frontend/e2e/` hem ön yüz hem test sahibine (sürüm 4 kaydı bulgu 2a)
    rows = ("| `frontend/`, `frontend/e2e/` | a-engineer | — |\n| `frontend/e2e/` | b-engineer | — |\n"
            "| `evals/` | ghost-engineer | — |\n")
    files = ["frontend/e2e/x.spec.ts", "evals/a.py", "tools/pyright/package.json", "backend/tests/modules/v/t.py",
             "backend/tests/__init__.py"]
    assert matrix_problems(_matrix_root(tmp_path, rows), files) == [
        "iki sahip: frontend/e2e → a-engineer, b-engineer",
        "sahip .claude/agents/'ta yok: ghost-engineer",
        "sahip §11 tablosunda yok: ghost-engineer",
        "sahipsiz: backend/tests/__init__.py",
        "sahipsiz: tools/pyright/package.json",
    ]


# --- 7. Önyükleme -----------------------------------------------------------------------------------------------------

def frontmatter(text: str) -> dict[str, object]:
    if not text.startswith("---\n"):
        return {}
    loaded: object = yaml.safe_load(text.split("\n---", 1)[0][4:])
    return {str(k): v for k, v in cast(dict[object, object], loaded).items()} if isinstance(loaded, dict) else {}


def preload_problems(root: Path) -> list[str]:
    skills = {p.parent.name for p in (root / ".claude" / "skills").glob("*/SKILL.md")}
    bad: list[str] = []
    for agent in sorted((root / ".claude" / "agents").glob("*.md")):
        listed = frontmatter(agent.read_text(encoding="utf-8")).get("skills")
        names = [str(s) for s in cast(list[object], listed)] if isinstance(listed, list) else []
        bad += [f"{agent.name}: skill yok: {s}" for s in names if s not in skills]
        if TEAM_WORKFLOW not in names:
            bad.append(f"{agent.name}: {TEAM_WORKFLOW} önyüklü değil")
    return bad


def test_agents_preload_existing_skills() -> None:
    assert preload_problems(ROOT) == []


def test_preload_catches_missing(tmp_path: Path) -> None:
    root = _write(tmp_path, {
        ".claude/skills/team-workflow/SKILL.md": "x\n",
        ".claude/agents/a.md": "---\nname: a\nskills:\n  - team-workflow\n---\n",
        ".claude/agents/b.md": "---\nname: b\nskills:\n  - gone-skill\n---\n",
        ".claude/agents/c.md": "---\nname: c\n---\n",
    })
    assert preload_problems(root) == [
        "b.md: skill yok: gone-skill", f"b.md: {TEAM_WORKFLOW} önyüklü değil", f"c.md: {TEAM_WORKFLOW} önyüklü değil"]


# --- 8. Kırık skill atfı ----------------------------------------------------------------------------------------------

def broken_skill_refs(root: Path, files: list[str]) -> list[str]:
    bad: list[str] = []
    for rel in files:
        if rel.startswith(HISTORY) or not (root / rel).is_file():
            continue
        try:
            text = (root / rel).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue                          # ikili dosya
        for no, line in enumerate(text.split("\n"), 1):
            bad += [f"{rel}:{no}: skill yok: {name}" for name in SKILL_REF.findall(line)
                    if not (root / ".claude" / "skills" / name / "SKILL.md").is_file()]
    return bad


def test_skill_references_resolve() -> None:
    assert broken_skill_refs(ROOT, tracked(ROOT)) == []


def test_skill_refs_catch_broken(tmp_path: Path) -> None:
    gone = ".claude/skills/" + "portal-screen"
    root = _write(tmp_path, {
        ".claude/skills/team-workflow/SKILL.md": "x\n",
        "frontend/src/lib/errors.ts": f"// bkz. {gone}\n// .claude/skills/team-workflow\n",
        "docs/denetim/2026-01-01-x.md": f"{gone}\n",          # tarihçe: tarama dışı
        "docs/planlar/X.md": f"{gone}\n",
    })
    files = ["frontend/src/lib/errors.ts", "docs/denetim/2026-01-01-x.md", "docs/planlar/X.md"]
    assert broken_skill_refs(root, files) == ["frontend/src/lib/errors.ts:1: skill yok: portal-screen"]
