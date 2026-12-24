"""Katalog yükleyici: hatalı şablon servisi başlatmaz; doğrulanmış rozet değerlendirme ister (docs/07)."""
from pathlib import Path

import pytest
import yaml

from hisar_core.errors import AppError
from modules.studio.adapters.catalog_files import load_catalog
from modules.studio.contract import MAX_SKILLS, Definition, PlanMode

CATALOG = Path(__file__).resolve().parents[4] / "catalog"

BASE = """slug: {slug}
version: 1
name: Deneme
description: Deneme şablonu
model: strong
tools: [search_documents]
system_prompt: Kısa cevap ver.
"""


def test_repository_catalog_is_valid():
    assert {"general-document", "hr-policy", "contract-review"} <= set(load_catalog(CATALOG, 6))


def test_repository_catalog_lists_only_vulnerability_analysis():
    """SGT Kabul 1: 9 şablon yüklenir, vitrinde yalnızca zafiyet etki analizi; öteki sekizi silinmez (`listed: false`).
    Kart metni zafiyet şablonunda (iki isteğe bağlı adım: talep ve rapor, Jira kaydı)."""
    catalog = load_catalog(CATALOG, 6)
    assert len(catalog) == 9
    assert [s for s, t in catalog.items() if t.listed] == ["vulnerability-impact-analysis"]
    vuln = catalog["vulnerability-impact-analysis"]
    assert vuln.data_note and len(vuln.how_it_works) == 4
    assert [s.optional for s in vuln.how_it_works] == [False, False, True, True]


@pytest.mark.parametrize("extra,message", [
    ("verified: true\n", "evaluation"),
    ("verified: true\nevaluation: {passed: 9, total: 10, date: '2026-10-04', report: x}\n", "evaluation"),
    ("tools: [rm]\n", "Bilinmeyen araç"),
])
def test_invalid_templates_stop_startup(tmp_path, extra, message):
    text = BASE.format(slug="deneme")
    if extra.startswith("tools"):
        text = text.replace("tools: [search_documents]\n", "")
    (tmp_path / "deneme.yaml").write_text(text + extra, encoding="utf-8")
    with pytest.raises(RuntimeError, match=message):
        load_catalog(tmp_path, 6)


def test_slug_must_match_filename(tmp_path):
    (tmp_path / "baska.yaml").write_text(BASE.format(slug="deneme"), encoding="utf-8")
    with pytest.raises(RuntimeError, match="slug"):
        load_catalog(tmp_path, 6)


def test_skills_load_and_compose():
    from modules.studio.adapters.catalog_files import load_skills
    from modules.studio.contract import Definition, compose_system_prompt

    skills = load_skills(CATALOG / "skills")
    assert {"formal-correspondence", "bullet-points", "short-answer"} <= set(skills)
    d = Definition("strong", "Temel talimat.", ("search_documents",), skills=("short-answer", "silinmis"))
    prompt = compose_system_prompt(d, skills)
    assert prompt.startswith("Temel talimat.\n\nEk yönergeler:\n- ") and "üç cümle" in prompt
    assert compose_system_prompt(Definition("strong", "x", ()), skills) == "x"


def test_unknown_skill_rejected_on_validation():
    from hisar_core.errors import AppError
    from modules.studio.contract import Definition

    with pytest.raises(AppError):
        Definition("strong", "x", (), skills=("yok",)).validated(6, frozenset({"short-answer"}))


def test_code_network_needs_code_exec_and_keeps_old_fingerprints():
    """ADR-053: ağ yalnızca kod çalıştırma açıkken; kapalıyken sözlükte yok (eski tanımların parmak izi aynı)."""
    from modules.studio.contract import Definition, fingerprint
    base = Definition("strong", "Kısa cevap ver.", ())
    assert "code_network" not in base.to_dict()
    assert Definition("strong", "Kısa cevap ver.", (), code_network=True).validated(6).code_network is False
    on = Definition("strong", "Kısa cevap ver.", (), code_exec=True, code_network=True).validated(6)
    assert on.code_network is True and Definition.from_dict(on.to_dict()) == on
    assert fingerprint(base, []) == fingerprint(Definition.from_dict(base.to_dict()), [])
    assert fingerprint(on, []) != fingerprint(Definition("strong", "Kısa cevap ver.", (), code_exec=True), [])


def test_prompt_limit_comes_from_tenant_constraint():
    """Talimat sınırı kodda sabit değil, kurum kısıtı (`assistant_prompt_max_chars`); aşınca alan ve sınır döner."""
    from hisar_core.errors import AppError
    from modules.studio.contract import Definition
    long = Definition("strong", "x" * 9000, ())
    assert long.validated(6).system_prompt == "x" * 9000             # tavan 20.000 (şablon / paket)
    with pytest.raises(AppError) as e:
        long.validated(6, max_prompt=8000)
    assert e.value.details == [{"field": "system_prompt", "issue": "max:8000"}]


def test_skill_limit_comes_from_caller_and_never_exceeds_ceiling():
    """KA: kurumun sınırı `skills_per_assistant`; şablon ve koşu yolunda yalnızca tavan."""
    skills = tuple(f"s{i}" for i in range(7))
    definition = Definition("strong", "Talimat", (), 0.2, skills=skills)
    assert definition.validated(6).skills == skills
    with pytest.raises(AppError) as low:
        definition.validated(6, max_skills=6)
    assert low.value.message == "En fazla 6 skill"
    many = Definition("strong", "Talimat", (), 0.2, skills=tuple(f"s{i}" for i in range(MAX_SKILLS + 1)))
    with pytest.raises(AppError) as high:
        many.validated(6, max_skills=MAX_SKILLS + 50)
    assert high.value.message == f"En fazla {MAX_SKILLS} skill"


def test_satisfaction_survey_outcome_matches_eval_set():
    """GS 6b (ADR-100): memnuniyet şablonu geçerli; şeması ölçüm setinin şemasıyla aynı (set şablonu ölçer, K15)."""
    import json

    template = load_catalog(CATALOG, 6)["satisfaction-survey"]
    outcome = template.definition.outcome
    assert outcome.validated() == outcome
    assert not template.verified                       # eşik (K7) sunucuda ölçülmeden doğrulanmış sayılmaz
    raw = yaml.safe_load((CATALOG / "satisfaction-survey.yaml").read_text(encoding="utf-8"))
    assert raw["plan_mode"] == "off" and template.definition.plan_mode is PlanMode.OFF     # PY K6: açıkça kapalı
    cases = json.loads((CATALOG.parent / "evals" / "voice_outcome" / "cases.json").read_text(encoding="utf-8"))
    assert outcome == type(outcome).from_dict(cases["schema"]).validated()


def test_vulnerability_workflow_rows_name_one_skill_each():
    """PY teslim (ai-quality K1): plan doğrulayıcı satırı planda bir kez kabul eder; satır başına tek beceri, sıra
    talimattaki gibi (jira en son), iki zorunlu satır başta; satır sayısı plan adımı varsayılanının (8) altında."""
    template = load_catalog(CATALOG, 6)["vulnerability-impact-analysis"]
    rows, skills = template.definition.workflow, template.definition.skills
    named = [[s for s in skills if f'"{s}"' in row.text] for row in rows]
    assert named == [["bulletin-reading"], ["vulnerability-impact-analysis"], ["change-request"], ["pdf-report"],
                     ["jira-issue-management"]]
    assert [row.required for row in rows] == [True, True, False, False, False]
    assert template.version == 3 and len(rows) < 8
