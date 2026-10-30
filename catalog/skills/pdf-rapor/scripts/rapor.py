"""JSON tanımından grafikli, Türkçe karakterleri doğru PDF rapor (Hisar pdf-rapor skill'i; sandbox'ta, ağ yok).

Kullanım:
  python rapor.py input/rapor.json output/rapor.pdf

JSON alanları (hepsi isteğe bağlı, başlık hariç):
  baslik, alt_baslik, ozet (paragraf), tablolar: [{baslik, sutunlar: [...], satirlar: [[...], ...]}],
  grafikler: [{baslik, tur: "cubuk" | "cizgi" | "pasta", etiketler: [...], seriler: {"ad": [sayılar]}, birim}],
  varsayimlar: [...]
Rakamları sen hesapla (kodla); bu betik yalnızca dizer ve çizer.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import cm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle  # noqa: E402

FONTS = os.path.join(matplotlib.get_data_path(), "fonts/ttf")
pdfmetrics.registerFont(TTFont("DejaVu", os.path.join(FONTS, "DejaVuSans.ttf")))      # Helvetica ğ, ş, ı, İ basmaz
pdfmetrics.registerFont(TTFont("DejaVu-Bold", os.path.join(FONTS, "DejaVuSans-Bold.ttf")))
plt.rcParams["font.family"] = "DejaVu Sans"
RENK = ["#2563eb", "#0891b2", "#65a30d", "#ea580c", "#9333ea", "#dc2626"]


def stiller() -> dict[str, ParagraphStyle]:
    s = getSampleStyleSheet()
    return {"baslik": ParagraphStyle("b", parent=s["Title"], fontName="DejaVu-Bold", fontSize=18, spaceAfter=4),
            "alt": ParagraphStyle("a", parent=s["Normal"], fontName="DejaVu", fontSize=10, textColor=colors.grey),
            "h2": ParagraphStyle("h", parent=s["Heading2"], fontName="DejaVu-Bold", fontSize=12, spaceBefore=10),
            "govde": ParagraphStyle("g", parent=s["Normal"], fontName="DejaVu", fontSize=10, leading=14)}


def tablo(t: dict) -> Table:
    veri = [[str(c) for c in t.get("sutunlar", [])]] + [[_hucre(v) for v in r] for r in t.get("satirlar", [])]
    tb = Table(veri, repeatRows=1, hAlign="LEFT")
    tb.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), "DejaVu"), ("FONTNAME", (0, 0), (-1, 0), "DejaVu-Bold"),
                            ("FONTSIZE", (0, 0), (-1, -1), 9),
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2ff")),
                            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                            ("ALIGN", (1, 1), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    return tb


def _hucre(v: object) -> str:
    if isinstance(v, float):
        return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")     # tr-TR: 1.234,56
    if isinstance(v, int):
        return f"{v:,}".replace(",", ".")
    return str(v)


def grafik(g: dict, yol: Path) -> Path:
    fig, ax = plt.subplots(figsize=(7, 3.4), dpi=150)
    etiket, seriler, tur = g.get("etiketler", []), g.get("seriler", {}), g.get("tur", "cubuk")
    if tur == "pasta":
        ad, degerler = next(iter(seriler.items()))
        ax.pie(degerler, labels=etiket, autopct="%1.0f%%", colors=RENK[: len(degerler)])
        ax.set_title(g.get("baslik", ad))
    else:
        n = max(len(seriler), 1)
        for i, (ad, degerler) in enumerate(seriler.items()):
            if tur == "cizgi":
                ax.plot(etiket, degerler, marker="o", label=ad, color=RENK[i % len(RENK)])
            else:
                x = [j + (i - (n - 1) / 2) * 0.8 / n for j in range(len(etiket))]
                ax.bar(x, degerler, width=0.8 / n, label=ad, color=RENK[i % len(RENK)])
        if tur != "cizgi":
            ax.set_xticks(range(len(etiket)), etiket, rotation=15, ha="right")
        ax.set_title(g.get("baslik", ""))
        ax.set_ylabel(g.get("birim", ""))
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: _hucre(int(v))))   # 1.000.000
        ax.spines[["top", "right"]].set_visible(False)
        if n > 1:
            ax.legend()
    fig.tight_layout()
    fig.savefig(yol)
    plt.close(fig)
    return yol


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("Kullanım: python rapor.py <tanım.json> <çıktı.pdf>")
    tanim, cikti = Path(sys.argv[1]), Path(sys.argv[2])
    if not tanim.is_file():
        sys.exit(f"Tanım dosyası yok: {tanim}")
    r = json.loads(tanim.read_text(encoding="utf-8"))
    if not r.get("baslik"):
        sys.exit("JSON'da 'baslik' gerekli")
    cikti.parent.mkdir(parents=True, exist_ok=True)
    st, akis = stiller(), []
    akis += [Paragraph(r["baslik"], st["baslik"]),
             Paragraph(r.get("alt_baslik") or date.today().strftime("%d.%m.%Y"), st["alt"]), Spacer(1, 10)]
    if r.get("ozet"):
        akis += [Paragraph("Yönetici özeti", st["h2"]), Paragraph(r["ozet"], st["govde"])]
    for t in r.get("tablolar", []):
        akis += [Paragraph(t.get("baslik", "Tablo"), st["h2"]), tablo(t)]
    for i, g in enumerate(r.get("grafikler", [])):
        png = grafik(g, cikti.with_name(f".{cikti.stem}-grafik-{i}.png"))
        akis += [Spacer(1, 8), Image(str(png), width=17 * cm, height=8.2 * cm)]
    if r.get("varsayimlar"):
        akis += [Paragraph("Varsayımlar", st["h2"])] + [Paragraph(f"• {v}", st["govde"]) for v in r["varsayimlar"]]
    SimpleDocTemplate(str(cikti), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                      bottomMargin=1.8 * cm, title=r["baslik"]).build(akis)
    for png in cikti.parent.glob(f".{cikti.stem}-grafik-*.png"):
        png.unlink()
    print(f"PDF hazır: {cikti} ({len(r.get('tablolar', []))} tablo, {len(r.get('grafikler', []))} grafik)")


if __name__ == "__main__":
    main()
