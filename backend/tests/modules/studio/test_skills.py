"""Skill deposu (ADR-045): SKILL.md ayrıştırma ve doğrulama, platform kataloğu, anlık görüntü, seçim."""
from pathlib import Path

import pytest

from hisar_core.errors import AppError
from hisar_core.frontmatter import split_front_matter
from modules.studio.adapters.catalog_files import load_skills
from modules.studio.contract import (
    FORMAT_BODY_MAX,
    Definition,
    Skill,
    check_files,
    compose_system_prompt,
    from_snapshot,
    select,
    skill_from_md,
)

CATALOG = Path(__file__).resolve().parents[4] / "catalog" / "skills"

MD = """---
name: jql-writing
description: Jira araması için JQL kuralları.
allowed-tools: mcp_search
metadata:
  title: JQL yazımı
  kind: task
  category: Jira
  version: '2'
---

# Kurallar
Proje anahtarı büyük harflidir.
"""


def test_platform_catalog_loads_with_both_kinds():
    skills = load_skills(CATALOG)
    assert {"short-answer", "bullet-points", "formal-correspondence", "step-by-step", "table-output", "routing"} <= set(skills)
    assert {"jql-writing", "jira-issue-management", "contract-review", "document-summary"} <= set(skills)
    assert all(s.kind == "format" for k, s in skills.items() if k in ("short-answer", "bullet-points"))
    assert skills["jql-writing"].kind == "task" and skills["jql-writing"].file("references/examples.md")
    assert skills["contract-review"].file("references/checklist.md")


def test_format_skill_prompt_is_unchanged_by_the_move():
    """YAML → SKILL.md taşıması talimatı değiştirmez (H3'teki metinle bayt bayt aynı)."""
    skills = load_skills(CATALOG)
    d = Definition("strong", "Temel talimat.", (), skills=("short-answer", "jql-writing"))
    assert compose_system_prompt(d, skills) == (
        "Temel talimat.\n\nEk yönergeler:\n- Soruyu doğrudan cevapla; en fazla üç cümle kullan. \"Elbette\", "
        "\"Harika soru\" gibi girişler yapma.\nAyrıntı istenirse ayrıca ver.")        # görev skill'i talimata girmez


def test_skill_md_parses_frontmatter():
    skill = skill_from_md("jql-writing", MD, {"references/a.md": "A"})
    assert (skill.name, skill.kind, skill.category, skill.version) == ("JQL yazımı", "task", "Jira", 2)
    assert skill.instruction.startswith("# Kurallar") and skill.allowed_tools == ("mcp_search",)
    assert skill_from_md("jql-writing", MD, {"references/a.md": "A"}).content_hash() == skill.content_hash()


@pytest.mark.parametrize("text, error", [
    ("gövde", "ön bilgisi"),
    (MD.replace("name: jql-writing", "name: baska"), "klasör adıyla"),
    (MD.replace("kind: task", "kind: arac"), "Tür"),
    (MD.replace("description: Jira araması için JQL kuralları.\n", ""), "Açıklama"),
    (MD.replace("kind: task", "kind: format").replace("Proje anahtarı", "x" * (FORMAT_BODY_MAX + 1)), "Yönerge"),
])
def test_invalid_skill_md_is_rejected(text, error):
    with pytest.raises(ValueError, match=error):
        skill_from_md("jql-writing", text)


def test_files_must_be_text_with_safe_paths_and_limits():
    assert check_files({"references/a.md": "x"}, 5, 1000, "task") == (("references/a.md", "x"),)
    for bad in ({"../a.md": "x"}, {"/abs.md": "x"}, {"a.exe": "x"}, {"SKILL.md": "x"}, {"a.md": "\x00"}):
        with pytest.raises(AppError):
            check_files(bad, 5, 1000, "task")
    with pytest.raises(AppError) as e:
        check_files({"a.md": "x"}, 5, 1000, "format")
    assert "Biçim" in e.value.message
    with pytest.raises(AppError) as e:
        check_files({"a.md": "x" * 2000}, 5, 1000, "task")
    assert e.value.code == "skill_too_large"


def test_installed_package_with_empty_file_still_opens():
    """Boş dosya kuralı yalnız kurum kaydında (`clean_content`): kurulu pazaryeri paketi her koşuda buradan okunur."""
    assert skill_from_md("jql-writing", MD, {"scripts/a.py": ""}).files == (("scripts/a.py", ""),)


def test_parse_requires_mapping():
    with pytest.raises(ValueError):
        split_front_matter("---\n- liste\n---\ngövde", "SKILL.md")


def test_snapshot_old_and_new_format_and_selection():
    task = Skill("jql", "JQL", "Jira", "d", "GÖVDE", kind="task", version=3, files=(("a.md", "A"),), source="kurum")
    restored = from_snapshot("jql", task.snapshot())
    assert restored == task
    legacy = from_snapshot("kisa", "Kısa yaz.")                           # H3 anlık görüntüsü: yalnızca metin
    assert legacy is not None and legacy.kind == "format" and legacy.instruction == "Kısa yaz."
    live = {"jql": task, "kisa": Skill("kisa", "Kısa", "", "d", "CANLI")}
    picked = select(("kisa", "jql", "silinmis"), live)
    assert [s.slug for s in picked.formats] == ["kisa"] and picked.task("jql") is task
    assert picked.missing == ("silinmis",)
    frozen = select(("kisa", "jql"), live, {"kisa": "YAYIN"})            # anlık görüntü varsa canlı depo kullanılmaz
    assert [s.instruction for s in frozen.formats] == ["YAYIN"] and frozen.tasks == () and frozen.missing == ("jql",)
