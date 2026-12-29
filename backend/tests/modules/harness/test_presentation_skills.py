"""SM adım 11: `presentation` ve `chart` skill'leri. Katalogdan yüklenir, bağımlı oldukları araç yerleşik araçtır ve
skill metnindeki örnek ile yerleşim kataloğu docgen sözleşmesiyle uyumlu kalır (`ChartSpec`, `Layout`)."""
import json
import re
from dataclasses import replace
from pathlib import Path

from modules.docgen.contract import Layout
from modules.docgen.domain.chart import check_chart
from modules.docgen.domain.grid import GRID_BLOCKS_MAX, GRID_COLUMNS, GRID_ROWS_MAX
from modules.harness.domain.assistant import AssistantDefinition
from modules.studio.adapters.catalog_files import load_skills
from modules.studio.contract import BUILTIN_TOOLS, FORMAT_BODY_MAX, Definition, SkillKind
from modules.studio.domain.dependencies import AGENT_TOOLS
from modules.studio.domain.publish import skill_updates
from tests.modules.docgen.support import chart

CATALOG = Path(__file__).resolve().parents[4] / "catalog" / "skills"
SKILLS = load_skills(CATALOG)


def test_skills_load_with_their_kinds():
    """Grafik ve sunum görev skill'i: yönerge `read_skill` ile (GRF); grafiğinki kısa kalır."""
    assert SKILLS["chart"].kind == SkillKind.TASK and len(SKILLS["chart"].instruction) <= FORMAT_BODY_MAX
    assert SKILLS["presentation"].kind == SkillKind.TASK and not SKILLS["presentation"].files


def test_presentation_depends_on_builtin_tool():
    """Skill araç vermez; bağımlı olduğu araç asistanda açılabilen yerleşik araçtır (studio `BUILTIN_TOOLS`)."""
    assert SKILLS["presentation"].allowed_tools == ("create_presentation",)
    assert set(SKILLS["presentation"].allowed_tools) <= set(BUILTIN_TOOLS) <= AGENT_TOOLS
    assert "create_presentation" in SKILLS["presentation"].instruction


def test_chart_example_is_valid_chart_spec():
    """Skill'deki `hisar-chart` örneği sözleşmenin yapı ve anlam denetiminden geçer (model örneği kopyalar)."""
    blocks = re.findall(r"```hisar-chart\n(.*?)\n```", SKILLS["chart"].instruction, re.DOTALL)
    assert len(blocks) == 1
    check_chart("chart", chart(json.loads(blocks[0])))


def test_published_chart_v1_stays_a_format_skill_until_republished():
    """GRF: v1 anlık görüntülü yayın, depo v2 iken de yönergeyi talimatta taşır; yayın penceresi v1 → v2 farkını gösterir."""
    definition = Definition("strong", "Raporla.", ("calculate",), skills=("chart",))
    v1 = replace(SKILLS["chart"], kind=SkillKind.FORMAT, version=1, category="Biçim", instruction="# Grafik\n\nEski yönerge.")
    snapshot = {"chart": v1.snapshot()}
    published = AssistantDefinition.from_definition("rapor", "Rapor", definition, SKILLS, snapshot)
    assert "Eski yönerge." in published.system_prompt and published.skills == ()
    draft = AssistantDefinition.from_definition("rapor", "Rapor", definition, SKILLS)
    assert draft.system_prompt == "Raporla." and draft.skills == (SKILLS["chart"],)
    updates = skill_updates(("chart",), SKILLS, snapshot)
    assert [(u.slug, u.name, u.published_version, u.current_version) for u in updates] == [("chart", "Grafik", 1, 2)]


def test_presentation_lists_every_catalog_layout():
    """Yerleşim tablosu docgen kataloğuyla aynı: eksik ya da olmayan yerleşim modeli araç hatasına götürür."""
    listed = set(re.findall(r"^\| `([a-z_]+)` \|", SKILLS["presentation"].instruction, re.MULTILINE))
    assert listed == {layout.value for layout in Layout if layout != Layout.GRID}
    text = SKILLS["presentation"].instruction
    assert "`layout: grid`" in text and f"{GRID_COLUMNS} sütun" in text
    assert f"en çok {GRID_ROWS_MAX}" in text and f"en çok {GRID_BLOCKS_MAX} blok" in text
