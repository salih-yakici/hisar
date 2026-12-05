"""CI kapsamı ve backend parçaları (.github/scripts/ci_parts.py, ADR-103): saf fonksiyonlar sahte kimliklerle; belge
listeleri ADR-103 madde 3 ile harfiyen aynı. Gerçek ağaçta `--collect-only` burada koşmaz (CI `backend-check` işi)."""
import importlib.util
import re

import yaml

from hisar_core.config import INFRA_DIR

ROOT = INFRA_DIR.parent
spec = importlib.util.spec_from_file_location("ci_parts", ROOT / ".github" / "scripts" / "ci_parts.py")
ci_parts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci_parts)

FULL = {"tests/db/test_a.py::test_x", "tests/core/test_b.py::test_y", "tests/test_c.py::test_z[1]"}


def test_partition_complete_and_disjoint_is_clean():
    parts = {1: {"tests/db/test_a.py::test_x"}, 2: {"tests/core/test_b.py::test_y"}, 3: {"tests/test_c.py::test_z[1]"}}
    assert ci_parts.partition_problems(FULL, parts) == []


def test_partition_missing_test():
    problems = ci_parts.partition_problems(FULL, {1: {"tests/db/test_a.py::test_x"}, 2: {"tests/core/test_b.py::test_y"},
                                                  3: set()})
    assert problems == ["hiçbir parçada yok: tests/test_c.py::test_z[1]"]


def test_partition_test_in_two_parts():
    parts = {1: {"tests/db/test_a.py::test_x"}, 2: {"tests/core/test_b.py::test_y", "tests/test_c.py::test_z[1]"},
             3: {"tests/test_c.py::test_z[1]"}}
    assert ci_parts.partition_problems(FULL, parts) == ["iki parçada (2, 3): tests/test_c.py::test_z[1]"]


def test_partition_extra_test():
    parts = {1: {"tests/db/test_a.py::test_x"}, 2: {"tests/core/test_b.py::test_y"},
             3: {"tests/test_c.py::test_z[1]", "tests/live/test_d.py::test_w"}}
    assert ci_parts.partition_problems(FULL, parts) == ["tam listede yok (fazla): tests/live/test_d.py::test_w"]


def test_docs_only():
    for docs in (["docs/planlar/X.md"], [".claude/x"], ["CLAUDE.md"], ["README.md", "docs/denetim/k.md"]):
        assert ci_parts.is_docs_only(docs), docs
    for code in (["docs/03-api-sozlesmesi.md"], ["docs/demo/x"], ["backend/x"], ["docs/planlar/X.md", "backend/x"],
                 [], ["frontend/README.md"], ["docsx/a.md"]):
        assert not ci_parts.is_docs_only(code), code


def test_last_part_ignores_every_other_part_path():
    last = max(ci_parts.PARTS)
    out = ci_parts.args(last)
    assert out[0] == "tests"
    others = [path for n, paths in ci_parts.PARTS.items() if n != last for path in paths]
    assert others and all(f"--ignore={path}" in out for path in others)
    assert len(out) == 1 + len(others)
    assert ci_parts.args(1) == list(ci_parts.PARTS[1])


def test_ci_backend_matrix_matches_parts():
    """Yeniden dengelemede parça eklenir ya da çıkarılır da ci.yml matrix'i güncellenmezse kırmızı."""
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    assert ci["jobs"]["backend"]["strategy"]["matrix"]["part"] == sorted(ci_parts.PARTS)


def test_scope_git_error_is_full_run():
    """Depoda olmayan SHA'lar: `git diff` hata verir, tam koşu (ADR-103 madde 3)."""
    assert ci_parts.scope("0" * 40, "f" * 40) == "docs_only=false"


def _adr103_lists() -> dict[str, list[str]]:
    """ADR-103 madde 3'teki `- <etiket>: ...` maddelerinin ters tırnaklı öğeleri (devam satırları dahil)."""
    text = (ROOT / "docs" / "adr" / "README.md").read_text(encoding="utf-8")
    section = re.search(r"^## ADR-103 .*?(?=^## ADR-|\Z)", text, re.M | re.S)
    assert section, "docs/adr/README.md: ADR-103 bölümü yok"
    items = re.findall(r"^ +- (Belge[^:]*): (.*?)(?=^ +- |^\s*$)", section.group(0), re.M | re.S)
    return {label: re.findall(r"`([^`]+)`", body) for label, body in items}


def test_docs_lists_equal_adr103():
    lists = _adr103_lists()
    assert lists == {
        "Belge": list(ci_parts.DOCS_PATHS),
        "Belge sayılmayan": list(ci_parts.DOCS_EXCLUDED),
        "Belge testleri": list(ci_parts.DOCS_TESTS),
    }
    assert all((ROOT / path).is_file() for path in ci_parts.DOCS_TESTS)
