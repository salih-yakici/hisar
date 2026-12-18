"""SM adım 11: `presentation` ve `chart` skill'leri. Katalogdan yüklenir, bağımlı oldukları araç yerleşik araçtır ve
skill metnindeki örnek ile yerleşim kataloğu docgen sözleşmesiyle uyumlu kalır (`ChartSpec`, `Layout`)."""
import json
import re
from pathlib import Path

from modules.docgen.contract import Layout
from modules.docgen.domain.chart import check_chart
from modules.docgen.domain.grid import GRID_BLOCKS_MAX, GRID_COLUMNS, GRID_ROWS_MAX
from modules.studio.adapters.catalog_files import load_skills
from modules.studio.contract import BUILTIN_TOOLS, FORMAT_BODY_MAX, SkillKind
from modules.studio.domain.dependencies import AGENT_TOOLS
from tests.modules.docgen.support import chart

CATALOG = Path(__file__).resolve().parents[4] / "catalog" / "skills"
SKILLS = load_skills(CATALOG)


def test_skills_load_with_their_kinds():
    """Grafik bloğu biçim skill'i (her turda talimatta, kısa); sunum görev skill'i (`read_skill` ile)."""
    assert SKILLS["chart"].kind == SkillKind.FORMAT and len(SKILLS["chart"].instruction) <= FORMAT_BODY_MAX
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


def test_presentation_lists_every_catalog_layout():
    """Yerleşim tablosu docgen kataloğuyla aynı: eksik ya da olmayan yerleşim modeli araç hatasına götürür."""
    listed = set(re.findall(r"^\| `([a-z_]+)` \|", SKILLS["presentation"].instruction, re.MULTILINE))
    assert listed == {layout.value for layout in Layout if layout != Layout.GRID}
    text = SKILLS["presentation"].instruction
    assert "`layout: grid`" in text and f"{GRID_COLUMNS} sütun" in text
    assert f"en çok {GRID_ROWS_MAX}" in text and f"en çok {GRID_BLOCKS_MAX} blok" in text
