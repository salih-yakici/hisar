"""reportlab'ın uyarlama modülü (TPD, ADR-042 eki): `reportlab/__init__.py` bu adı kendisi içe aktarır.

Yerleşik Helvetica, Times ve Courier ğ, ş, ı, İ ve ₺ basmaz; on iki ad aynı genişlikteki Arimo, Tinos ve Cousine'e
(Debian fonts-croscore) bağlanır. Cousine'de (Courier) ₺ yok.
Symbol ve ZapfDingbats yerleşik kalır. reportlab bu modüldeki ImportError'ı yutar: bağlantıyı Dockerfile derlemede,
`k8s_escape_check.py` kümede denetler.
"""
from reportlab.pdfbase.pdfmetrics import registerFont, registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont

FONT_DIR = "/usr/share/fonts/truetype/croscore"
FAMILIES = {                                                    # düz, kalın, italik, kalın italik
    "helvetica": ("Arimo", ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique")),
    "times": ("Tinos", ("Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic")),
    "courier": ("Cousine", ("Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique")),
}
FACES = ("Regular", "Bold", "Italic", "BoldItalic")

for family, (typeface, names) in FAMILIES.items():
    for name, face in zip(names, FACES, strict=True):
        registerFont(TTFont(name, f"{FONT_DIR}/{typeface}-{face}.ttf"))
    # registerFont her adı kendi ailesi yapar ve <b> / <i> eşlemesini siler: reportlab'ın hazır eşlemesi geri kurulur
    # (adla: <font name="Helvetica-Bold"><i>; en son aile adıyla)
    normal, bold, italic, bold_italic = names
    registerFontFamily(bold, bold, bold, bold_italic, bold_italic)
    registerFontFamily(italic, italic, bold_italic, italic, bold_italic)
    registerFontFamily(bold_italic)
    registerFontFamily(normal, *names)
    registerFontFamily(family, *names)
