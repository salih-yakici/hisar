"""SD: asistan → katalog şablonu. Kuruma özgü parçalar çıkar; sonuç katalog yükleyicisinden geçer (gidiş-dönüş)."""
import pytest
import yaml

from hisar_core.config import INFRA_DIR
from hisar_core.errors import AppError
from modules.studio.adapters.catalog_files import load_catalog, load_skills
from modules.studio.contract import Definition, Delegate, PlanMode
from modules.studio.domain.template_export import DESCRIPTION_TODO, export_template

CATALOG = INFRA_DIR.parent / "catalog"
SKILLS = frozenset(load_skills(CATALOG / "skills"))
FULL = Definition("strong", "Sen satın alma asistanısın.", ("search_documents", "calculate"), 0.1, "markdown", 12,
                  ("excel-report", "kurum-ozel-skill"), ("jira", "stripe-baglantim"), mcp_write=True, code_exec=True,
                  api_write="approve", delegates=(Delegate("hukuk", "sözleşme sorularında"),), code_network=True,
                  browser=True, plan_mode=PlanMode.WHEN_NEEDED)


def _export(definition=FULL, **kw):
    args = dict(catalog_skills=SKILLS, cards=("atlassian-cloud", "stripe", "atlassian-cloud"), collections=2,
                groups=1, max_tools=6) | kw
    return export_template("satin-alma", "Satın alma", "Teklif kıyaslar.", definition, **args)


def test_tenant_specific_parts_are_dropped_and_only_card_names_kept():
    out = _export()
    d = out.document
    for key in ("mcp", "mcp_write", "api_write", "api_auto_tools", "delegates", "collection_ids", "allowed_groups"):
        assert key not in d
    assert d["skills"] == ["excel-report"] and d["tools"] == ["search_documents", "calculate"]
    assert d["code_exec"] and d["code_network"] and d["browser"] and "task_memory" not in d
    assert d["plan_mode"] == "when_needed" and "planning" not in d           # PY K3: eski anahtar yazılmaz
    assert (d["slug"], d["version"], d["verified"], d["category"]) == ("satin-alma", 1, False, "Genel")
    assert out.dropped == {"koleksiyon": 2, "bağlantı": 2, "alt asistan": 1, "erişim grubu": 1,
                           "kurumun skill'i": 1, "yazma ayarı": 1}
    assert out.cards == ("atlassian-cloud", "stripe")                    # tekil, yalnızca kart adı


def test_round_trip_through_the_catalog_loader(tmp_path):
    """Dışa aktarılan dosya katalog dizinine konunca yükleyici kabul eder (aynı kurallar)."""
    (tmp_path / "skills").symlink_to(CATALOG / "skills")
    out = _export()
    (tmp_path / "satin-alma.yaml").write_text(yaml.safe_dump(out.document, allow_unicode=True, sort_keys=False),
                                              encoding="utf-8")
    loaded = load_catalog(tmp_path, 6)["satin-alma"]
    assert loaded.definition.browser and loaded.definition.skills == ("excel-report",)
    assert loaded.definition.mcp == () and loaded.definition.delegates == ()


def test_empty_description_gets_placeholder_and_bad_slug_is_refused():
    out = export_template("bos", "Boş açıklama", None, Definition("strong", "x", (), 0.2), catalog_skills=SKILLS,
                          cards=(), collections=0, groups=0, max_tools=6)
    assert out.document["description"] == DESCRIPTION_TODO and out.dropped == {}
    with pytest.raises(AppError) as exc:
        export_template("x", "Kısa", "a", Definition("strong", "x", (), 0.2), catalog_skills=SKILLS, cards=(),
                        collections=0, groups=0, max_tools=6)
    assert exc.value.code == "template_export_invalid"
