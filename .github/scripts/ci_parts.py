"""CI kapsamı ve backend parçaları (ADR-103, ANAYASA §9): tek kaynak.

    python3 .github/scripts/ci_parts.py args <n>             # n. parçanın pytest argümanları (backend dizininden)
    python3 .github/scripts/ci_parts.py docs-tests           # belge testleri (backend dizininden yol)
    python3 .github/scripts/ci_parts.py check                # parçaların birleşimi tam listeye eşit, kesişim boş
    python3 .github/scripts/ci_parts.py scope <taban> <uç>   # docs_only=true|false (GITHUB_OUTPUT satırı)

`DOCS_PATHS`, `DOCS_EXCLUDED` ve `DOCS_TESTS` ADR-103 madde 3'teki listelerle harfiyen aynıdır
(`backend/tests/test_ci_parts.py` eşitlik testi); değiştirmek anayasa değişikliğidir. `PARTS` hariç: eksiksizliğini
`check` denetler. Son parça "geri kalan her şey"dir: öteki parçaların yolları `--ignore=` ile çıkarılır, ileride eklenen
her dizin kendiliğinden ona düşer. Yalnızca standart kütüphane.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"

# Backend dizinine göre yollar; son parça boş: "tests eksi öteki parçalar" (ADR-103 madde 1)
PARTS: dict[int, tuple[str, ...]] = {
    1: ("tests/db", "tests/modules"),
    2: ("tests/portal_api", "tests/core", "tests/agent_service", "tests/conformance"),
    3: (),
}
# ADR-103 madde 3 (harfiyen): belge, belge sayılmayan, belge testleri
DOCS_PATHS = ("docs/**", ".claude/**", "CLAUDE.md", "README.md")
DOCS_EXCLUDED = ("docs/03-api-sozlesmesi.md", "docs/demo/**")
DOCS_TESTS = (
    "backend/tests/test_agent_docs.py",
    "backend/tests/test_modules.py",
    "backend/tests/test_update_plan.py",
    "backend/tests/test_tl_approval_check.py",
    "backend/tests/test_ci_parts.py",
    "backend/tests/test_english_code.py",
    "backend/tests/test_agent_hooks.py",
)


def _matches(path: str, pattern: str) -> bool:
    """`dizin/**` dizinin altındaki her dosya; öteki desenler tam yol."""
    if pattern.endswith("/**"):
        return path.startswith(pattern[:-2])
    return path == pattern


def is_docs_only(files: list[str]) -> bool:
    """Değişen her dosya belge mi; boş liste kod sayılır (tam koşu)."""
    return bool(files) and all(
        any(_matches(f, p) for p in DOCS_PATHS) and not any(_matches(f, p) for p in DOCS_EXCLUDED) for f in files)


def args(part: int) -> list[str]:
    """Parçanın pytest argümanları; son parça `tests` ve öteki parçaların `--ignore=` yolları."""
    if part not in PARTS:
        raise ValueError(f"bilinmeyen parça: {part} (geçerli: {sorted(PARTS)})")
    if PARTS[part]:
        return list(PARTS[part])
    return ["tests", *(f"--ignore={path}" for n, paths in PARTS.items() if n != part for path in paths)]


def partition_problems(full: set[str], parts: dict[int, set[str]]) -> list[str]:
    """Parçalar tam listeyi eksiksiz ve ayrık örtmüyorsa sorunlar (kimlik adıyla); örtüyorsa boş."""
    problems: list[str] = []
    seen: dict[str, int] = {}
    for n in sorted(parts):
        for test in sorted(parts[n]):
            if test in seen:
                problems.append(f"iki parçada ({seen[test]}, {n}): {test}")
            else:
                seen[test] = n
    problems += [f"hiçbir parçada yok: {test}" for test in sorted(full - seen.keys())]
    problems += [f"tam listede yok (fazla): {test}" for test in sorted(seen.keys() - full)]
    return problems


def _collect(extra: list[str]) -> set[str]:
    """`pytest --collect-only -q` kimlikleri (backend dizininden); toplama hatası çıkış 1."""
    run = subprocess.run(["uv", "run", "--frozen", "pytest", "--collect-only", "-q", *extra],
                         cwd=BACKEND, capture_output=True, text=True, check=False)
    if run.returncode != 0:
        sys.stderr.write(run.stdout[-4000:] + run.stderr[-4000:])
        raise SystemExit(f"toplama başarısız (çıkış {run.returncode}): pytest --collect-only {' '.join(extra)}")
    return {line.strip() for line in run.stdout.splitlines() if "::" in line}


def check() -> int:
    full = _collect([])
    problems = partition_problems(full, {n: _collect(args(n)) for n in PARTS})
    for problem in problems:
        print(problem)
    print(f"{len(full)} test, {len(PARTS)} parça: {'sorun yok' if not problems else f'{len(problems)} sorun'}")
    return 1 if problems else 0


def changed_files(base: str, head: str) -> list[str] | None:
    """Birleşme tabanından uca değişen dosyalar; `git` hata verirse None."""
    run = subprocess.run(["git", "diff", "--name-only", f"{base}...{head}"],
                         cwd=ROOT, capture_output=True, text=True, check=False)
    return [line for line in run.stdout.splitlines() if line] if run.returncode == 0 else None


def scope(base: str, head: str) -> str:
    """`docs_only=true` yalnızca bütün dosyalar belgeyse; boş fark ya da hata tam koşu (ADR-103 madde 3)."""
    files = changed_files(base, head)
    return f"docs_only={'true' if files is not None and is_docs_only(files) else 'false'}"


def main(argv: list[str]) -> int:
    match argv:
        case ["args", part]:
            print(" ".join(args(int(part))))
        case ["docs-tests"]:
            print(" ".join(path.removeprefix("backend/") for path in DOCS_TESTS))
        case ["check"]:
            return check()
        case ["scope", base, head]:
            print(scope(base, head))
        case _:
            print(__doc__, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
