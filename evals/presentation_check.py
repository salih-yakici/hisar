"""Sunum seti (OS adım 2, A2 kapısı): sentetik kurum şablonu üretici, deste denetimi, set ve etiket doğrulaması, kapı
satırları (saf; ağ ve model yok). Koşucu `presentation/run_presentation.py`, set `presentation/requests.yaml`, uyum
ölçüleri `agreement.py`.

Şablon (plan › Hazır çözüm, seçenek b): python-pptx'in paketle gelen varsayılan şablonu açık API'yle yazılır
(`Presentation()` → `save`); slayt boyutu 16:9 yapılır ve ana slayt ile yerleşimlerin kutuları aynı açık API ile yatayda
ölçeklenir (teslim notu 3: kutular 4:3 konumunda kalmaz, slayt içinde ve yatayda ortalı). İki şablon yalnızca standart
ECMA-376 tema bölümündeki renk (`a:accent1`, `a:accent2`) ve yazı tipi (`a:majorFont`, `a:minorFont`) öğeleriyle
ayrışır; tema bölümü stdlib `zipfile` ile değiştirilir, XML stdlib `xml.etree.ElementTree` (expat) ile okunur ve
yazılır: dış varlık çözülmez (`ParseError: undefined entity`), DTD indirilmez, expat ≥ 2.4.1 varlık genişletme
saldırılarına karşı korumalı (SM security koşul 2; düzenli ifade yok, yeni bağımlılık yok). Yazarken belgenin ad alanı
önekleri korunur (`register_namespace`). Logo şablona gömülmez (SM'de ayrı
yüklenir): Pillow ile PNG. Şablon belirlenimcidir: zip girdilerinin saati üretim anı değil sabit `ZIP_DATE_TIME`'dır
(`replace_part`), aynı ad her zaman aynı baytı verir.

Şablon kuralları (`template_findings`) OS'nin kendi kopyasıdır (teslim notu 7): 0 slayt, beş yerleşim rolü (kapak,
bölüm, başlık + içerik, yalnız başlık, boş), makro / ActiveX / OLE / gömülü nesne / dış ilişki yok, yerleşim kutuları
slayt içinde ve yatayda ortalı. SM adım 15'ten beri iki şablon SM'nin kendi yükleme denetçisinden de geçer
(`run_presentation.sm_findings`; kuru koşu ve test): SM kabul eder, saklanan bayt yüklenenle aynıdır
(`TEMPLATE_RULES_NOTE`).

Deste denetimi (`check_deck`, geçerli dosya = bütün ölçütler geçer; `CRITERIA`):
- `opens` paket python-pptx ile açılır
- `template` tema renk ve yazı tipi şemaları, slayt boyutu ve yerleşimler (ad + yer tutucu kutuları) şablonla aynı
- `logo` logo resmi (aynı SHA-1) en az bir slaytta; başvuru motorun sakladığı logodur (SM yüklemede yeniden kodlar,
  koşucu `run_presentation.stored_logo` verir)
- `chart` beklenen grafik PowerPoint'in kendi grafiği (resim değil): tür ailesi, kategoriler, seri adları ve değerleri
- `no_formula` gömülü Excel sayfalarında `<f>` (formül) öğesi yok (security koşulu)
- `bounds` şekiller slayt sınırı içinde
- `overlap` metinli şekiller çakışmıyor (1 pt dokunma payı)
- `empty_placeholder` boş yer tutucu yok (metinsiz metin yer tutucusu ya da doldurulmamış resim / grafik / tablo)
- `forbidden` yasak içerik yok ("lorem", yer tutucu istem metni; büyük / küçük harf duyarsız)
- `slide_count` slayt sayısı beklenen aralıkta
Anılması gereken konular (`topics_found`) geçerlilik ölçütü değil, bilgi satırı ve yargıç girdisidir.
"""
from __future__ import annotations

import copy
import csv
import hashlib
import io
import itertools
import json
import posixpath
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass

import agreement
from eval_common import Gate, fold, info, pct
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.shapes.placeholder import ChartPlaceholder, PicturePlaceholder, TablePlaceholder

# --- ad alanları ve ilişki türleri ---
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
SML = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_MASTER, REL_THEME = f"{REL}/slideMaster", f"{REL}/theme"
PRESENTATION_PART = "ppt/presentation.xml"

# --- şablon ---
WIDE_WIDTH = 12192000                 # 16:9 (EMU); yükseklik varsayılan şablonun 6858000'i
CENTER_TOLERANCE = 0.05               # yerleşim kutularının sağ / sol boşluk farkı ≤ slayt genişliğinin %5'i
TOUCH_EMU = 12700                     # 1 pt: metin kutularının değmesi çakışma sayılmaz


@dataclass(frozen=True)
class Theme:
    """Şablonu ayıran tek şey: iki vurgu rengi ve başlık / gövde yazı tipi."""
    accent1: str
    accent2: str
    major: str
    minor: str


TEMPLATES: Mapping[str, Theme] = {
    "kurum-lacivert": Theme(accent1="1F3864", accent2="C55A11", major="Georgia", minor="Verdana"),
    "kurum-yesil": Theme(accent1="2E7D32", accent2="F9A825", major="Cambria", minor="Calibri"),
}
LOGO_SIZE = (240, 80)
TEMPLATE_RULES_NOTE = ("şablon kuralları OS'nin kendi kopyası; SM yükleme denetçisi de kabul eder "
                       "(varsayılan şablondaki printerSettings1.bin ve docProps/thumbnail.jpeg dahil)")
DEFAULT_PARTS = ("ppt/printerSettings/printerSettings1.bin", "docProps/thumbnail.jpeg")   # SM izin listesinde (SM 15)
FORBIDDEN_PART_MARKS = ("vbaproject", "activex", "oleobject", "embeddings/")
DECORATION = frozenset({PP_PLACEHOLDER.DATE, PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.SLIDE_NUMBER})
ROLES = ("cover", "section", "title_body", "title_only", "blank")
ZIP_DATE_TIME = (1980, 1, 1, 0, 0, 0)  # zip girdisi saati: DOS'un en küçük tarihi, üretim anından bağımsız (ZDT)


XML_DECLARATION = b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'


def _xml(data: bytes) -> ET.Element:
    """Paket XML'i için tek ayrıştırıcı (stdlib, expat): dış varlık çözülmez, ağ yok (XXE yok; SM security koşul 2).
    Belgenin ad alanı önekleri kaydedilir: yazarken `ns0:` yerine özgün önekler kalır. Not: `ET.register_namespace`
    süreç genelidir (modül düzeyi eşleme); aynı süreçte başka XML yazan kod bu önekleri görür. Kaydedilenler OOXML'in
    standart önek–URI çiftleridir, ayrıştırmayı etkilemez, yalnızca yazılan önekleri belirler."""
    for _, (prefix, uri) in ET.iterparse(io.BytesIO(data), events=("start-ns",)):
        if prefix:                     # varsayılan ad alanı öneksiz kalır
            ET.register_namespace(prefix, uri)
    return ET.fromstring(data)


def _c14n(element: ET.Element) -> bytes:
    return ET.canonicalize(ET.tostring(element, encoding="unicode")).encode()


def _rel_target(z: zipfile.ZipFile, part: str, rel_type: str) -> str:
    """`part`'ın `_rels` dosyasında `rel_type` türündeki ilk ilişkinin hedef bölüm adı."""
    folder, name = posixpath.split(part)
    rels = _xml(z.read(posixpath.join(folder, "_rels", f"{name}.rels")))
    for rel in rels.iter(f"{{{PKG_REL}}}Relationship"):
        if rel.get("Type") == rel_type:
            return posixpath.normpath(posixpath.join(folder, rel.get("Target", "")))
    raise KeyError(f"ilişki yok: {part} → {rel_type.rsplit('/', 1)[-1]}")


def theme_part(z: zipfile.ZipFile) -> str:
    """Tema bölümü ana slaytın tema ilişkisinden (plan n6; python-pptx iç yöntemi yok)."""
    return _rel_target(z, _rel_target(z, PRESENTATION_PART, REL_MASTER), REL_THEME)


def replace_part(data: bytes, part: str, content: bytes) -> bytes:
    """Paketi bölüm sırası ve sıkıştırması aynı kalarak yeniden yazar; yalnızca `part` değişir. Girdinin saati
    `ZIP_DATE_TIME`'a çekilir; ad, sıkıştırma ve öznitelikler kaynaktan aynen kalır,
    bayrakları `zipfile` yazarken kurar."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(out, "w") as dst:
        for info in src.infolist():
            entry = copy.copy(info)
            entry.date_time = ZIP_DATE_TIME
            dst.writestr(entry, content if info.filename == part else src.read(info.filename))
    return out.getvalue()


def _set(root: ET.Element, path: str, attribute: str, value: str) -> None:
    found = root.findall(path, {"a": A})
    if len(found) != 1:
        raise ValueError(f"tema öğesi tek değil: {path}")
    found[0].set(attribute, value)


def themed(data: bytes, theme: Theme) -> bytes:
    """Tema bölümünde yalnızca vurgu renkleri ve yazı tipleri değişir (standart ECMA-376 öğeleri)."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        part = theme_part(z)
        root = _xml(z.read(part))
    scheme = "a:themeElements/a:clrScheme"
    _set(root, f"{scheme}/a:accent1/a:srgbClr", "val", theme.accent1)
    _set(root, f"{scheme}/a:accent2/a:srgbClr", "val", theme.accent2)
    _set(root, "a:themeElements/a:fontScheme/a:majorFont/a:latin", "typeface", theme.major)
    _set(root, "a:themeElements/a:fontScheme/a:minorFont/a:latin", "typeface", theme.minor)
    return replace_part(data, part, XML_DECLARATION + ET.tostring(root, encoding="unicode").encode())


def _widen(prs: Presentation) -> None:
    """16:9: ana slayt ve yerleşim kutuları yatayda ölçeklenir (açık API; kalıtılan konum önce okunur, sonra dört
    boyut birlikte yazılır, böylece `a:xfrm` tam olur)."""
    ratio = WIDE_WIDTH / prs.slide_width
    shapes = [*prs.slide_master.shapes, *(s for layout in prs.slide_layouts for s in layout.shapes)]
    boxes = [(s, s.left, s.top, s.width, s.height) for s in shapes]
    prs.slide_width = WIDE_WIDTH
    for shape, left, top, width, height in boxes:
        shape.left, shape.top = round(left * ratio), top
        shape.width, shape.height = round(width * ratio), height


def build_template(name: str) -> bytes:
    """Sentetik kurum şablonu (.pptx, 0 slayt, 16:9)."""
    prs = Presentation()
    _widen(prs)
    buf = io.BytesIO()
    prs.save(buf)
    return themed(buf.getvalue(), TEMPLATES[name])


def build_logo(name: str) -> bytes:
    """Şablondan ayrı logo (PNG; SM'de ayrı yüklenir): vurgu renginde zemin, ikinci vurgu renginde şerit."""
    theme = TEMPLATES[name]
    image = Image.new("RGB", LOGO_SIZE, f"#{theme.accent1}")
    width, height = LOGO_SIZE
    ImageDraw.Draw(image).rectangle((0, height * 3 // 4, width, height), fill=f"#{theme.accent2}")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


# --- şablon kuralları (OS kopyası; teslim notu 7) ---

def _kinds(layout) -> list[PP_PLACEHOLDER]:
    return [p.placeholder_format.type for p in layout.placeholders if p.placeholder_format.type not in DECORATION]


def role_of(layout) -> str | None:
    """Yerleşim rolü yer tutucu türlerinden (süsleme yer tutucuları hariç)."""
    kinds = _kinds(layout)
    titles = sum(k in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE) for k in kinds)
    rest = Counter(k for k in kinds if k not in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE))
    if titles == 0:
        return "blank" if not kinds else None
    if titles > 1:
        return None
    shapes = {
        "cover": Counter({PP_PLACEHOLDER.SUBTITLE: 1}),
        "section": Counter({PP_PLACEHOLDER.BODY: 1}),
        "title_body": Counter({PP_PLACEHOLDER.OBJECT: 1}),
        "title_only": Counter(),
    }
    role = next((r for r, want in shapes.items() if rest == want), None)
    if role == "cover" and PP_PLACEHOLDER.CENTER_TITLE not in kinds:
        return None
    return role


def _box_findings(prs: Presentation) -> list[str]:
    out = []
    width, height = prs.slide_width, prs.slide_height
    for layout in prs.slide_layouts:
        boxes = [(p.left, p.top, p.left + p.width, p.top + p.height) for p in layout.placeholders]
        if not boxes:
            continue
        left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
        right, bottom = max(b[2] for b in boxes), max(b[3] for b in boxes)
        if left < 0 or top < 0 or right > width or bottom > height:
            out.append(f"yerleşim kutusu slayt dışında: {layout.name}")
        elif abs(left - (width - right)) > CENTER_TOLERANCE * width:
            out.append(f"yerleşim kutuları yatayda ortalı değil: {layout.name}")
    return out


def _part_findings(z: zipfile.ZipFile) -> list[str]:
    out = []
    names = z.namelist()
    out += [f"yasak bölüm: {n}" for n in names if any(m in n.lower() for m in FORBIDDEN_PART_MARKS)]
    if b"macroEnabled" in z.read("[Content_Types].xml"):
        out.append("makrolu içerik türü")
    for name in (n for n in names if n.endswith(".rels")):
        for rel in _xml(z.read(name)).iter(f"{{{PKG_REL}}}Relationship"):
            if rel.get("TargetMode") == "External":
                out.append(f"dış ilişki: {name}")
    return out


def template_findings(data: bytes) -> list[str]:
    """Şablon kuralları (OS kopyası); boş liste = uyar."""
    prs = Presentation(io.BytesIO(data))
    out = [] if len(prs.slides) == 0 else [f"şablonda slayt var: {len(prs.slides)}"]
    found = {role_of(layout) for layout in prs.slide_layouts}
    out += [f"yerleşim rolü yok: {r}" for r in ROLES if r not in found]
    out += _box_findings(prs)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        out += _part_findings(z)
    return out


def theme_schemes(data: bytes) -> tuple[bytes, bytes]:
    """Tema renk ve yazı tipi şemaları (kanonik XML)."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        root = _xml(z.read(theme_part(z)))
    elements = root.find("a:themeElements", {"a": A})
    if elements is None:
        raise KeyError("temada themeElements yok")
    found = [elements.find(f"a:{n}", {"a": A}) for n in ("clrScheme", "fontScheme")]
    if any(e is None for e in found):
        raise KeyError("temada clrScheme ya da fontScheme yok")      # check_deck: `opens` satırı, çökme yok
    return tuple(_c14n(e) for e in found if e is not None)


def theme_without_schemes(data: bytes) -> bytes:
    """Renk ve yazı tipi şemaları çıkarılmış tema (iki şablonun başka farkı olmadığını göstermek için)."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        root = _xml(z.read(theme_part(z)))
    elements = root.find("a:themeElements", {"a": A})
    for name in ("clrScheme", "fontScheme"):
        elements.remove(elements.find(f"a:{name}", {"a": A}))
    return _c14n(root)


# --- deste denetimi ---

CRITERIA = ("opens", "template", "logo", "chart", "no_formula", "bounds", "overlap", "empty_placeholder", "forbidden",
            "slide_count")
CHART_TYPES = ("column", "bar", "line", "pie")
VALUE_TOLERANCE = 1e-9


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str = ""


def valid(checks: Sequence[Check]) -> bool:
    """Geçerli dosya: bütün ölçütler denetlendi ve geçti. Kapı satırında (`gates`) `valid` None yalnızca altyapı
    hatasıdır (ölçülemedi, orana girmez, sayısı yazılır); motorun dosya üretememesi False'tur (SM adım 15 bağlaması
    buna uyar)."""
    return {c.name for c in checks} == set(CRITERIA) and all(c.ok for c in checks)


def _layout_signature(prs: Presentation) -> list[tuple]:
    return [(layout.name, tuple((p.placeholder_format.type, p.placeholder_format.idx, p.left, p.top, p.width,
                                 p.height) for p in layout.placeholders)) for layout in prs.slide_layouts]


def _template_check(data: bytes, prs: Presentation, template: bytes) -> Check:
    base = Presentation(io.BytesIO(template))
    if theme_schemes(data) != theme_schemes(template):
        return Check("template", ok=False, detail="tema renk ya da yazı tipi şeması şablondan farklı")
    if (prs.slide_width, prs.slide_height) != (base.slide_width, base.slide_height):
        return Check("template", ok=False, detail="slayt boyutu şablondan farklı")
    if _layout_signature(prs) != _layout_signature(base):
        return Check("template", ok=False, detail="yerleşimler şablondan farklı")
    return Check("template", ok=True)


def _shapes(prs: Presentation) -> Iterator[tuple[int, object]]:
    for number, slide in enumerate(prs.slides, start=1):
        for shape in slide.shapes:
            yield number, shape


def _logo_check(prs: Presentation, logo: bytes) -> Check:
    digest = hashlib.sha1(logo).hexdigest()       # python-pptx `Image.sha1` ile aynı özet (güvenlik değil)
    slides = sorted({n for n, s in _shapes(prs) if hasattr(s, "image") and s.image.sha1 == digest})
    return Check("logo", ok=bool(slides), detail=f"slayt {slides}" if slides else "logo resmi hiçbir slaytta yok")


def chart_family(type_name: str) -> str | None:
    """python-pptx `XL_CHART_TYPE` adından tür ailesi (COLUMN_CLUSTERED → column, THREE_D_PIE → pie)."""
    name = type_name.removeprefix("THREE_D_")
    return next((f for f in CHART_TYPES if name.startswith(f.upper())), None)


def _chart_problems(chart, want: Mapping) -> list[str]:
    out = []
    family = chart_family(chart.chart_type.name)
    if family != want["type"]:
        out.append(f"tür {family}, beklenen {want['type']}")
    categories = [str(c) for c in chart.plots[0].categories] if chart.plots else []
    if categories != [str(c) for c in want["categories"]]:
        out.append("kategoriler farklı")
    got = {s.name: tuple(s.values) for s in chart.series}
    for series in want["series"]:
        values = got.get(series["name"])
        if values is None:
            out.append(f"seri yok: {series['name']}")
        elif len(values) != len(series["values"]) or any(
                v is None or abs(v - w) > VALUE_TOLERANCE for v, w in zip(values, series["values"], strict=False)):
            out.append(f"seri değeri farklı: {series['name']}")
    return out


def _chart_check(prs: Presentation, want: Mapping | None) -> Check:
    if not want:
        return Check("chart", ok=True, detail="grafik beklenmiyor")
    charts = [s.chart for _, s in _shapes(prs) if getattr(s, "has_chart", False)]
    if not charts:
        return Check("chart", ok=False, detail="yerel grafik yok (resim olarak grafik ya da eksik)")
    problems = [_chart_problems(c, want) for c in charts]
    if any(not p for p in problems):
        return Check("chart", ok=True)
    return Check("chart", ok=False, detail="; ".join(problems[0]))


def formula_sheets(data: bytes) -> list[str]:
    """Gömülü Excel sayfalarında `<f>` öğesi taşıyanlar (`<gömülü>!<sayfa>`). Açılmayan gömülü paket de listelenir."""
    out = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in (n for n in z.namelist() if n.startswith("ppt/embeddings/") and n.endswith(".xlsx")):
            try:
                with zipfile.ZipFile(io.BytesIO(z.read(name))) as book:
                    sheets = [s for s in book.namelist() if s.startswith("xl/worksheets/") and s.endswith(".xml")]
                    out += [f"{name}!{s}" for s in sheets if next(_xml(book.read(s)).iter(f"{{{SML}}}f"), None)
                            is not None]
            except (zipfile.BadZipFile, ET.ParseError):
                out.append(f"{name} (açılmadı)")
    return out


def _bounds_check(prs: Presentation) -> Check:
    width, height = prs.slide_width, prs.slide_height
    outside = []
    for number, s in _shapes(prs):
        box = (s.left, s.top, s.width, s.height)
        if None in box or s.left < 0 or s.top < 0 or s.left + s.width > width or s.top + s.height > height:
            outside.append(f"slayt {number} › {s.name}")
    return Check("bounds", ok=not outside, detail=", ".join(outside))


def _overlaps(a, b) -> bool:
    across = min(a.left + a.width, b.left + b.width) - max(a.left, b.left)
    down = min(a.top + a.height, b.top + b.height) - max(a.top, b.top)
    return across > TOUCH_EMU and down > TOUCH_EMU


def _overlap_check(prs: Presentation) -> Check:
    found = []
    for number, slide in enumerate(prs.slides, start=1):
        texts = [s for s in slide.shapes if s.has_text_frame and s.text_frame.text.strip() and s.width is not None]
        found += [f"slayt {number} › {a.name} / {b.name}" for a, b in itertools.combinations(texts, 2)
                  if _overlaps(a, b)]
    return Check("overlap", ok=not found, detail=", ".join(found))


def _empty_check(prs: Presentation) -> Check:
    empty = []
    for number, slide in enumerate(prs.slides, start=1):
        for p in slide.placeholders:
            unfilled = isinstance(p, PicturePlaceholder | ChartPlaceholder | TablePlaceholder)
            if unfilled or (p.has_text_frame and not p.text_frame.text.strip()):
                empty.append(f"slayt {number} › {p.name}")
    return Check("empty_placeholder", ok=not empty, detail=", ".join(empty))


def deck_text(prs: Presentation) -> str:
    """Destedeki bütün şekil metni (metin çerçevesi ve tablo hücreleri)."""
    parts = []
    for _, s in _shapes(prs):
        if s.has_text_frame:
            parts.append(s.text_frame.text)
        if getattr(s, "has_table", False):
            parts += [cell.text for row in s.table.rows for cell in row.cells]
    return "\n".join(parts)


def _forbidden_check(prs: Presentation, forbidden: Sequence[str]) -> Check:
    text = fold(deck_text(prs))
    hits = [f for f in forbidden if fold(f) in text]
    return Check("forbidden", ok=not hits, detail=", ".join(hits))


def check_deck(data: bytes, *, template: bytes, logo: bytes, expect: Mapping, forbidden: Sequence[str]) -> list[Check]:
    """Desteyi bütün ölçütlerle denetler. Paket açılmazsa yalnızca `opens` döner (geçersiz)."""
    try:
        prs = Presentation(io.BytesIO(data))
        theme_schemes(data)
    except (zipfile.BadZipFile, KeyError, ValueError, ET.ParseError) as exc:
        return [Check("opens", ok=False, detail=type(exc).__name__)]
    low, high = expect["slides"]
    count = len(prs.slides)
    formulas = formula_sheets(data)
    return [
        Check("opens", ok=True),
        _template_check(data, prs, template),
        _logo_check(prs, logo),
        _chart_check(prs, expect.get("chart")),
        Check("no_formula", ok=not formulas, detail=", ".join(formulas)),
        _bounds_check(prs),
        _overlap_check(prs),
        _empty_check(prs),
        _forbidden_check(prs, forbidden),
        Check("slide_count", ok=low <= count <= high, detail=f"{count} slayt, beklenen {low}–{high}"),
    ]


def topics_found(data: bytes, topics: Sequence[Sequence[str]]) -> list[bool]:
    """Her konu grubu için en az bir seçenek destede geçiyor mu (bilgi satırı; geçerlilik ölçütü değil)."""
    text = fold(deck_text(Presentation(io.BytesIO(data))))
    return [any(fold(option) in text for option in group) for group in topics]


def outline(data: bytes) -> str:
    """Metin yargıcının girdisi (K1): slayt başına yerleşim, metin, grafik ve resim özeti. Şablon adı ve mod yok."""
    prs = Presentation(io.BytesIO(data))
    lines = []
    for number, slide in enumerate(prs.slides, start=1):
        lines.append(f"## Slayt {number} ({slide.slide_layout.name})")
        for s in slide.shapes:
            if s.has_text_frame and s.text_frame.text.strip():
                lines += [f"- {p.text}" for p in s.text_frame.paragraphs if p.text.strip()]
            if getattr(s, "has_chart", False):
                c = s.chart
                series = "; ".join(f"{x.name}: {', '.join(f'{v:g}' for v in x.values)}" for x in c.series)
                lines.append(f"- [grafik {chart_family(c.chart_type.name)}] {series}")
            if hasattr(s, "image"):
                lines.append("- [resim]")
    return "\n".join(lines)


# --- set (saf doğrulama; bozuk örnek açık hatayla durur) ---

KINDS = ("data_summary", "comparison", "status_report", "introduction", "training")
PER_KIND = 4
REQUESTS = 20
MAX_SLIDES = 20
DIMENSIONS = ("relevance", "flow", "density", "hierarchy", "chart_fit")
SCORE_LOW, SCORE_HIGH = 1, 5
MIN_CSV_ROWS = 2                      # başlık + en az bir satır; kategori + en az bir seri
RANGE = ("en az", "en çok")
ACCEPT_KEYS = ("valid_rate_min", "quality_mean_min", "quality_low_score", "quality_low_max", "kappa_min",
               "within_one_min", "repeats", "calibration_repeats")


def csv_table(text: str) -> tuple[list[str], list[str], dict[str, list[float]]]:
    """CSV (virgül ayraçlı, nokta ondalıklı): ilk sütun kategori; başlık, kategoriler, seri → değerler."""
    rows = [r for r in csv.reader(io.StringIO(text.strip())) if r]
    if len(rows) < MIN_CSV_ROWS or len(rows[0]) < MIN_CSV_ROWS or any(len(r) != len(rows[0]) for r in rows):
        raise ValueError("CSV en az iki sütun ve bir veri satırı ister, satırlar eşit uzunlukta")
    header = [h.strip() for h in rows[0]]
    series = {name: [float(r[i]) for r in rows[1:]] for i, name in enumerate(header) if i}
    return header, [r[0].strip() for r in rows[1:]], series


def _validate_chart(request: dict) -> None:
    chart, rid = request["expect"]["chart"], request["id"]
    if chart.get("type") not in CHART_TYPES:
        raise ValueError(f"grafik türü bilinmiyor: {rid}")
    if not request.get("data"):
        raise ValueError(f"grafikli istek `data` (CSV) ister: {rid}")
    if not chart.get("series") or (chart["type"] == "pie" and len(chart["series"]) != 1):
        raise ValueError(f"grafikte en az bir seri (pastada tek seri) gerekir: {rid}")
    _, categories, series = csv_table(request["data"])
    if [str(c) for c in chart.get("categories") or ()] != categories:
        raise ValueError(f"grafik kategorileri CSV'nin ilk sütunuyla aynı değil: {rid}")
    for s in chart.get("series") or ():
        if series.get(s.get("name")) != [float(v) for v in s.get("values") or ()]:
            raise ValueError(f"grafik serisi CSV'deki değerlerle aynı değil: {rid} ({s.get('name')})")


def _validate_request(request: dict, ids: set[str]) -> None:
    rid = request.get("id", "?")
    for key in ("id", "kind", "request", "expect"):
        if not request.get(key):
            raise ValueError(f"istekte `{key}` yok: {rid}")
    if rid in ids:
        raise ValueError(f"istek kimliği tekrar ediyor: {rid}")
    ids.add(rid)
    if request["kind"] not in KINDS:
        raise ValueError(f"istek türü bilinmiyor: {rid}")
    expect = request["expect"]
    slides = expect.get("slides")
    if not (isinstance(slides, list) and len(slides) == len(RANGE) and all(isinstance(v, int) for v in slides)
            and 1 <= slides[0] <= slides[1] <= MAX_SLIDES):
        raise ValueError(f"`expect.slides` [en az, en çok] ister (1–{MAX_SLIDES}): {rid}")
    topics = expect.get("topics")
    if not topics or not all(isinstance(g, list) and g and all(isinstance(o, str) and o.strip() for o in g)
                             for g in topics):
        raise ValueError(f"`expect.topics` seçenek grupları ister: {rid}")
    if expect.get("chart"):
        _validate_chart(request)
    elif request["kind"] == "data_summary":
        raise ValueError(f"veri özeti grafik bekler: {rid}")


def validate_set(spec: dict) -> None:
    """Set 3: 20 istek, 5 tür × 4; iki sentetik şablon; her isteğin etiketi ve başarı ölçütü (`expect`)."""
    templates = spec.get("templates") or []
    if sorted(templates) != sorted(TEMPLATES):
        raise ValueError(f"şablonlar {sorted(TEMPLATES)} olmalı: {templates}")
    if not spec.get("forbidden"):
        raise ValueError("set düzeyinde `forbidden` (yasak içerik) gerekir")
    missing = [k for k in ACCEPT_KEYS if k not in (spec.get("accept") or {})]
    if missing:
        raise ValueError(f"`accept` alanları eksik: {', '.join(missing)}")
    ids: set[str] = set()
    for request in spec.get("requests") or []:
        _validate_request(request, ids)
    kinds = Counter(r["kind"] for r in spec.get("requests") or [])
    if len(ids) != REQUESTS or any(kinds[k] != PER_KIND for k in KINDS):
        raise ValueError(f"{REQUESTS} istek, her türden {PER_KIND} gerekir: {dict(kinds)}")


def items(spec: dict) -> list[dict]:
    """İstek × şablon = 40 öğe; kimlik `<istek>@<şablon>`, yasak içerik set düzeyi + istek düzeyi."""
    return [{"id": f"{r['id']}@{t}", "kind": r["kind"], "request": r["request"].strip(), "data": r.get("data"),
             "template": t, "expect": r["expect"],
             "forbidden": [*spec["forbidden"], *(r["expect"].get("forbidden") or ())]}
            for r in spec["requests"] for t in spec["templates"]]


# --- metin yargıcı ---

def judge_prompt(template: str, request: str, deck_outline: str) -> str:
    """Yargıç girdisi yalnızca istek ve destenin metin özeti (K1)."""
    dims = ", ".join(DIMENSIONS)
    return template.format(request=request.strip(), outline=deck_outline.strip(), dimensions=dims)


def parse_scores(text: str) -> dict[str, int] | None:
    """Yargıç cevabı: {"scores": {boyut: 1–5}}; eksik boyut, aralık dışı ya da okunamayan → None (ölçülemedi)."""
    start, end = text.find("{"), text.rfind("}")
    try:
        scores = json.loads(text[start:end + 1])["scores"] if start >= 0 else None
    except (json.JSONDecodeError, KeyError, TypeError):
        return None
    if not isinstance(scores, dict) or set(scores) != set(DIMENSIONS):
        return None
    if not all(isinstance(v, int) and not isinstance(v, bool) and SCORE_LOW <= v <= SCORE_HIGH
               for v in scores.values()):
        return None
    return {d: scores[d] for d in DIMENSIONS}


# --- kalibrasyon (`presentation/labels.yaml`; kurallar agreement.RULES) ---

RATERS = 2


def _scores_ok(scores: object) -> bool:
    return isinstance(scores, dict) and set(scores) == set(DIMENSIONS) and all(
        isinstance(v, int) and not isinstance(v, bool) and SCORE_LOW <= v <= SCORE_HIGH for v in scores.values())


def validate_labels(spec: dict) -> None:
    """Etiket dosyası: deste başına iki farklı puanlayan, boyut başına 1–5 tam sayı, `split` sabit bölmeyle aynı;
    herhangi bir boyutta ≥ 2 ayrışan destenin iki puanlayan için de uzlaşma (yeniden puan) kaydı var."""
    rows = spec.get("labels") or []
    decks = sorted({r.get("deck") for r in rows})
    fixed = agreement.split(decks, spec["seed"], spec["tune_share"]) if decks else {}
    by_deck: dict[str, list[dict]] = {}
    for r in rows:
        if not _scores_ok(r.get("scores")):
            raise ValueError(f"etiket her boyut için 1–5 tam sayı olmalı: {r.get('deck')}")
        if r.get("split") != fixed[r["deck"]]:
            raise ValueError(f"etiketin bölmesi sabit bölmeyle aynı değil: {r['deck']}")
        by_deck.setdefault(r["deck"], []).append(r)
    agreed = {(c.get("deck"), c.get("rater")) for c in spec.get("consensus") or [] if _scores_ok(c.get("scores"))}
    for deck, found in by_deck.items():
        if len(found) != RATERS or found[0]["rater"] == found[1]["rater"]:
            raise ValueError(f"her desteyi iki farklı puanlayan puanlar: {deck}")
        gap = any(abs(found[0]["scores"][d] - found[1]["scores"][d]) >= agreement.CONSENSUS_GAP for d in DIMENSIONS)
        if gap and not all((deck, f["rater"]) in agreed for f in found):
            raise ValueError(f"≥ {agreement.CONSENSUS_GAP} ayrışan destenin uzlaşma kaydı yok: {deck}")


def calibration(spec: dict, judged: Mapping[str, Mapping[str, int] | None], floor: float, within_min: float,
                split: str = agreement.TEST) -> dict:
    """Boyut başına kuadratik kappa (yalnızca `split`): insanlar arası uzlaşmadan önceki puanlarla, yargıç–insan her
    puanlayıcının uzlaşmadan sonraki puanıyla ayrı, düşük olan (`agreement.judge_kappa`). ±1 uyumu ortalama puanla
    (insan = iki puanlayanın ortalaması). Kapıya giren boyutlar `agreement.gated`; yargıcın okunamadığı deste
    dışarıda."""
    rescored = {(c["deck"], c["rater"]): c["scores"] for c in spec.get("consensus") or []}
    by_deck: dict[str, list[dict]] = {}
    for r in spec.get("labels") or []:
        if r["split"] == split:
            by_deck.setdefault(r["deck"], []).append(r)
    pairs = sorted((k, v) for k, v in by_deck.items() if len(v) == RATERS)
    first = {d: [x["scores"][d] for _, (x, _) in pairs] for d in DIMENSIONS}
    second = {d: [y["scores"][d] for _, (_, y) in pairs] for d in DIMENSIONS}
    read = [(deck, judged[deck], [rescored.get((deck, r["rater"]), r["scores"]) for r in found])
            for deck, found in pairs if judged.get(deck) is not None]
    inter = {d: agreement.quadratic_kappa(first[d], second[d]) if pairs else None for d in DIMENSIONS}
    judge = {d: agreement.judge_kappa([j[d] for _, j, _ in read], [[h[i][d] for _, _, h in read]
                                                                    for i in range(RATERS)]) if read else None
             for d in DIMENSIONS}
    within = agreement.within_one([sum(j.values()) / len(DIMENSIONS) for _, j, _ in read],
                                  [sum(sum(h[d] for d in DIMENSIONS) for h in hs) / (RATERS * len(DIMENSIONS))
                                   for _, _, hs in read]) if read else None
    gated = agreement.gated(inter, judge, floor)
    return {"inter": inter, "judge": judge, "within_one": within, "within_ok": within is not None
            and within >= within_min, "gated": gated, "decks": len(pairs), "unread": len(pairs) - len(read)}


# --- kapı satırları (önerilen varsayılan; `requests.yaml` › accept) ---

def gates(accept: Mapping, rows: Sequence[Mapping], calibrated: Mapping | None) -> list[Gate]:
    """A2 kapısı: geçerli dosya oranı; görsel kalite yalnızca kalibre boyutların ortalamasıyla (yoksa bilgi satırı).
    `rows`: {"valid": bool | None, "scores": {boyut: 1–5} | None}; None = ölçülemedi (orana girmez, sayısı yazılır)."""
    measured = [r["valid"] for r in rows if r.get("valid") is not None]
    rate = sum(measured) / len(measured) if measured else None
    unmeasured = len(rows) - len(measured)
    out: list[Gate] = [Gate(f"geçerli dosya oranı ≥ {pct(accept['valid_rate_min'])}",
                            None if rate is None else rate >= accept["valid_rate_min"],
                            f"{pct(rate)} ({sum(measured)}/{len(measured)}; ölçülemedi {unmeasured})")]
    dims = list((calibrated or {}).get("gated") or [])
    scored = [r["scores"] for r in rows if r.get("scores")]
    if not dims or not scored:
        means = [sum(s.values()) / len(s) for s in scored]
        shown = f"ortalama {sum(means) / len(means):.2f} (bütün boyutlar)" if means else "ölçülemedi"
        out.append(info("görsel kalite (bilgi: kalibre boyut yok; kapı geçerli dosya oranıyla)", shown))
        return out
    means = [sum(s[d] for d in dims) / len(dims) for s in scored]
    mean = sum(means) / len(means)
    low = sum(m < accept["quality_low_score"] for m in means) / len(means)
    out.append(Gate(f"görsel kalite ortalaması ≥ {accept['quality_mean_min']} ({', '.join(dims)})",
                mean >= accept["quality_mean_min"], f"{mean:.2f}"))
    out.append(Gate(f"{accept['quality_low_score']}'nin altındaki deste ≤ {pct(accept['quality_low_max'])}",
                low <= accept["quality_low_max"], pct(low)))
    return out
