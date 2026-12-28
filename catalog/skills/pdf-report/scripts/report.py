"""JSON tanımından grafikli, Türkçe karakterleri doğru PDF rapor (Hisar pdf-report skill'i; sandbox'ta, ağ yok).

Kullanım:
  python report.py input/report.json output/report.pdf

JSON alanları (hepsi isteğe bağlı, başlık hariç):
  title, subtitle, summary (paragraf), tables: [{title, columns: [...], rows: [[...], ...]}],
  charts: [{title, type: "bar" | "line" | "pie", labels: [...], series: {"ad": [sayılar]}, unit}],
  assumptions: [...]
Rakamları sen hesapla (kodla); bu betik yalnızca dizer ve çizer.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import matplotlib.ticker
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

plt.switch_backend("Agg")                     # ekransız sandbox: ilk çizimden önce dosyaya çizen arka uç
FONTS = os.path.join(matplotlib.get_data_path(), "fonts/ttf")
pdfmetrics.registerFont(TTFont("DejaVu", os.path.join(FONTS, "DejaVuSans.ttf")))      # Helvetica ğ, ş, ı, İ basmaz
pdfmetrics.registerFont(TTFont("DejaVu-Bold", os.path.join(FONTS, "DejaVuSans-Bold.ttf")))
plt.rcParams["font.family"] = "DejaVu Sans"
CHART_TYPES = ("bar", "line", "pie")
COLORS = ["#2563eb", "#0891b2", "#65a30d", "#ea580c", "#9333ea", "#dc2626"]


def build_styles() -> dict[str, ParagraphStyle]:
    s = getSampleStyleSheet()
    return {"title": ParagraphStyle("b", parent=s["Title"], fontName="DejaVu-Bold", fontSize=18, spaceAfter=4),
            "subtitle": ParagraphStyle("a", parent=s["Normal"], fontName="DejaVu", fontSize=10, textColor=colors.grey),
            "h2": ParagraphStyle("h", parent=s["Heading2"], fontName="DejaVu-Bold", fontSize=12, spaceBefore=10),
            "body": ParagraphStyle("g", parent=s["Normal"], fontName="DejaVu", fontSize=10, leading=14)}


def build_table(t: dict) -> Table:
    data = [[str(c) for c in t.get("columns", [])]] + [[_cell(v) for v in r] for r in t.get("rows", [])]
    tb = Table(data, repeatRows=1, hAlign="LEFT")
    tb.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), "DejaVu"), ("FONTNAME", (0, 0), (-1, 0), "DejaVu-Bold"),
                            ("FONTSIZE", (0, 0), (-1, -1), 9),
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2ff")),
                            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                            ("ALIGN", (1, 1), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    return tb


def _cell(v: object) -> str:
    if isinstance(v, float):
        return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")     # tr-TR: 1.234,56
    if isinstance(v, int):
        return f"{v:,}".replace(",", ".")
    return str(v)


def build_chart(g: dict, input_path: Path) -> Path:
    chart_labels, series, chart_type = g.get("labels", []), g.get("series", {}), g.get("type", "bar")
    if chart_type not in CHART_TYPES:
        sys.exit(f"Bilinmeyen grafik türü: {chart_type}. Geçerli: {', '.join(CHART_TYPES)}")
    fig, ax = plt.subplots(figsize=(7, 3.4), dpi=150)
    if chart_type == "pie":
        chart_name, values = next(iter(series.items()))
        ax.pie(values, labels=chart_labels, autopct="%1.0f%%", colors=COLORS[: len(values)])
        ax.set_title(g.get("title", chart_name))
    else:
        n = max(len(series), 1)
        for i, (chart_name, values) in enumerate(series.items()):
            if chart_type == "line":
                ax.plot(chart_labels, values, marker="o", label=chart_name, color=COLORS[i % len(COLORS)])
            else:
                x = [j + (i - (n - 1) / 2) * 0.8 / n for j in range(len(chart_labels))]
                ax.bar(x, values, width=0.8 / n, label=chart_name, color=COLORS[i % len(COLORS)])
        if chart_type != "line":
            ax.set_xticks(range(len(chart_labels)), chart_labels, rotation=15, ha="right")
        ax.set_title(g.get("title", ""))
        ax.set_ylabel(g.get("unit", ""))
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: _cell(int(v))))   # 1.000.000
        ax.spines[["top", "right"]].set_visible(False)
        if n > 1:
            ax.legend()
    fig.tight_layout()
    fig.savefig(input_path)
    plt.close(fig)
    return input_path


def main() -> None:
    match sys.argv[1:]:
        case [spec_arg, output_arg]:
            spec, output_path = Path(spec_arg), Path(output_arg)
        case _:
            sys.exit("Kullanım: python report.py <tanım.json> <çıktı.pdf>")
    if not spec.is_file():
        sys.exit(f"Tanım dosyası yok: {spec}")
    r = json.loads(spec.read_text(encoding="utf-8"))
    if not r.get("title"):
        sys.exit("JSON'da 'title' gerekli")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    st, story = build_styles(), []
    subtitle = r.get("subtitle") or datetime.now(UTC).date().strftime("%d.%m.%Y")
    story += [Paragraph(r["title"], st["title"]), Paragraph(subtitle, st["subtitle"]), Spacer(1, 10)]
    if r.get("summary"):
        story += [Paragraph("Yönetici özeti", st["h2"]), Paragraph(r["summary"], st["body"])]
    for t in r.get("tables", []):
        story += [Paragraph(t.get("title", "Tablo"), st["h2"]), build_table(t)]
    for i, g in enumerate(r.get("charts", [])):
        png = build_chart(g, output_path.with_name(f".{output_path.stem}-grafik-{i}.png"))
        story += [Spacer(1, 8), Image(str(png), width=17 * cm, height=8.2 * cm)]
    if r.get("assumptions"):
        story += [Paragraph("Varsayımlar", st["h2"])] + [Paragraph(f"• {v}", st["body"]) for v in r["assumptions"]]
    SimpleDocTemplate(str(output_path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                      bottomMargin=1.8 * cm, title=r["title"]).build(story)
    for png in output_path.parent.glob(f".{output_path.stem}-grafik-*.png"):
        png.unlink()
    print(f"PDF hazır: {output_path} ({len(r.get('tables', []))} tablo, {len(r.get('charts', []))} grafik)")


if __name__ == "__main__":
    main()
