"""docgen testlerinin ortak parçaları: sözleşme tiplerinden yapı doğrulayıcı (taşıma katmanının yapacağı gibi,
`pydantic.TypeAdapter`, JSON yolunda katı kip) ve örnek sunum."""
import json
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from modules.docgen.contract import ChartSpec, Deck

SAMPLES = json.loads((Path(__file__).parent / "chart_samples.json").read_text(encoding="utf-8"))
CHARTS: TypeAdapter[ChartSpec] = TypeAdapter(ChartSpec)
DECKS: TypeAdapter[Deck] = TypeAdapter(Deck)


def chart(spec: dict[str, Any]) -> ChartSpec:
    return CHARTS.validate_json(json.dumps(spec), strict=True)


def deck(payload: dict[str, Any]) -> Deck:
    return DECKS.validate_json(json.dumps(payload), strict=True)


COLUMN = {"schema_version": 1, "type": "column", "categories": ["Ç1", "Ç2"],
          "series": [{"name": "Gelir", "values": [10, 12.5]}], "unit": "mn TL"}
TABLE = {"header": ["Bölge", "Satış"], "rows": [["Ege", "120"], ["Marmara", "340"]]}
KPI = {"value": "%12", "label": "Büyüme"}

# Çekirdek 12 yerleşimin geçerli birer örneği, isteğe bağlı yer tutucu alanları dolu (ızgara ayrıca)
LAYOUT_SAMPLES: dict[str, dict[str, Any]] = {
    "cover": {"title": "2026 Strateji", "subtitle": "Yönetim kurulu"},
    "section": {"title": "Pazar", "subtitle": "Bölgelere göre görünüm"},
    "title_bullets": {"title": "Özet", "bullets": ["Gelir arttı", "Maliyet düştü"]},
    "two_column": {"title": "Durum", "left": {"bullets": ["A"]}, "right": {"heading": "B", "bullets": ["B1", "B2"]}},
    "comparison": {"title": "Önce / sonra", "left": {"heading": "Önce", "bullets": ["Elle"]},
                   "right": {"heading": "Sonra", "bullets": ["Otomatik"]}},
    "chart": {"title": "Gelir", "chart": COLUMN},
    "chart_text": {"title": "Gelir", "chart": COLUMN, "bullets": ["Ç2 güçlü"]},
    "kpis": {"title": "Göstergeler", "kpis": [KPI, {"value": "4,2 mn", "label": "Kullanıcı", "note": "aylık"}, KPI]},
    "table": {"title": "Bölgeler", "table": TABLE},
    "timeline": {"title": "Yol haritası", "steps": [{"label": f"Ç{i}", "text": f"Adım {i}"} for i in range(1, 6)]},
    "highlight": {"title": "Pilot sonucu", "statement": "%40 daha hızlı", "text": "Pilot ölçümü",
                  "source": "Operasyon"},
    "closing": {"title": "Teşekkürler", "text": "Sorular"},
}


def slide(layout: str, **overrides: Any) -> dict[str, Any]:
    return {"layout": layout, "vars": {**LAYOUT_SAMPLES[layout], **overrides}}


# Boş isteğe bağlı yer tutucu alanı (6e): yerleşim → (boşaltılan alan, sade rol değeri); ızgara ayrıca (başlıksız)
SPARE_FIELDS: dict[str, tuple[str, str]] = {
    "cover": ("subtitle", "title_only"), "section": ("subtitle", "title_only"), "closing": ("text", "title_only"),
    "highlight": ("title", "blank"),
}
UNTITLED_GRID = {"layout": "grid", "blocks": [{"kind": "text", "col": 1, "span": 12, "row": 1, "text": "Özet"}]}


def bare(layout: str) -> dict[str, Any]:
    """Yerleşimin örneği, isteğe bağlı yer tutucu alanı verilmemiş."""
    field = SPARE_FIELDS[layout][0]
    return {"layout": layout, "vars": {k: v for k, v in LAYOUT_SAMPLES[layout].items() if k != field}}


SPARE_SLIDES = [bare(layout) for layout in SPARE_FIELDS] + [UNTITLED_GRID]


def payload(*slides: dict[str, Any], **fields: Any) -> dict[str, Any]:
    return {"schema_version": 1, "title": "Sunum", "slides": list(slides), **fields}
