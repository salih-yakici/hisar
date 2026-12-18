"""Sunum ölçüm seti (OS adım 2, A2 kapısı): set biçimi, sentetik şablon üretici ve kuralları, deste denetiminin her
ölçütü (iyi deste ve her biri tek ölçütü kırmızı yapan bozuk desteler), metin yargıcı girdisi, kalibrasyon, kapı
satırları ve kuru koşu (saf; model ve ağ yok). Yanlış denetim, yanlış A2 kararı demektir. Ölçüm sunucuda (SM adım 15).

Desteler test sırasında python-pptx'in açık yazma API'siyle kurulur (emsal `test_parsers.py`); paket bozmaları
(açılmayan paket, şablonsuz tema, `<f>` içeren gömülü Excel) yalnızca stdlib `zipfile` ile bölüm değiştirerek."""
import importlib.util
import io
import socket
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE

EVALS = Path(__file__).resolve().parents[2] / "evals"
for folder in (EVALS, EVALS / "presentation"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module                # dataclass modülü sys.modules'ta arar
    spec.loader.exec_module(module)
    return module


runner = _load("evals_presentation_run_presentation_os", EVALS / "presentation" / "run_presentation.py")
pc = runner.pc
ag = pc.agreement
SPEC = runner.load_set()
ENTRY = next(e for e in SPEC["entries"] if e["id"] == "ds-ceyrek-satis@kurum-lacivert")
TEMPLATE = pc.build_template("kurum-lacivert")
LOGO = pc.build_logo("kurum-lacivert")
SHEET = "xl/worksheets/sheet1.xml"
EMBEDDED = "ppt/embeddings/Microsoft_Excel_Sheet1.xlsx"


# --- set ---

def test_set_has_twenty_requests_five_kinds_and_two_templates():
    assert len(SPEC["requests"]) == 20 and len(SPEC["entries"]) == 40
    kinds = [r["kind"] for r in SPEC["requests"]]
    assert {k: kinds.count(k) for k in pc.KINDS} == dict.fromkeys(pc.KINDS, 4)
    assert sorted(SPEC["templates"]) == sorted(pc.TEMPLATES)
    assert all(e["expect"]["slides"] and e["expect"]["topics"] for e in SPEC["entries"])
    assert all(e["expect"].get("chart") for e in SPEC["entries"] if e["kind"] == "data_summary")
    assert {"lorem", "click to add"} <= {f.lower() for f in ENTRY["forbidden"]}
    assert {e["expect"]["chart"]["type"] for e in SPEC["entries"] if e["expect"].get("chart")} == set(pc.CHART_TYPES)


def test_chart_expectation_comes_from_the_attached_csv():
    header, categories, series = pc.csv_table(ENTRY["data"])
    assert header[0] == "Çeyrek" and categories == ["Ç1", "Ç2", "Ç3", "Ç4"]
    assert series["İç Anadolu"] == [280, 300, 295, 318]


def _first(spec, kind=None):
    return next(r for r in spec["requests"] if kind is None or r["kind"] == kind)


@pytest.mark.parametrize(("breaks", "message"), [
    (lambda s: _first(s).pop("expect"), "expect"),
    (lambda s: s["requests"][1].update(id=s["requests"][0]["id"]), "tekrar"),
    (lambda s: s["requests"].pop(), "her türden"),
    (lambda s: _first(s, "data_summary")["expect"]["chart"]["series"][0]["values"].__setitem__(0, 999), "CSV'deki"),
    (lambda s: _first(s, "data_summary")["expect"]["chart"].update(categories=["x"]), "kategorileri"),
    (lambda s: _first(s, "data_summary")["expect"].pop("chart"), "veri özeti"),
    (lambda s: _first(s, "data_summary").pop("data"), "CSV"),
    (lambda s: next(r for r in s["requests"] if (r["expect"].get("chart") or {}).get("type") == "pie")["expect"]
     ["chart"]["series"].append({"name": "Pay", "values": [1, 2, 3, 4, 5]}), "pastada tek seri"),
    (lambda s: _first(s)["expect"].update(slides=[5, 3]), "slides"),
    (lambda s: _first(s)["expect"].update(topics=[]), "topics"),
    (lambda s: s.update(templates=["kurum-lacivert", "kurum-mor"]), "şablonlar"),
    (lambda s: s["accept"].pop("valid_rate_min"), "accept"),
])
def test_broken_example_stops_with_clear_error(breaks, message):
    import yaml

    spec = yaml.safe_load(runner.SET_FILE.read_text(encoding="utf-8"))
    breaks(spec)
    with pytest.raises(ValueError, match=message):
        pc.validate_set(spec)


def test_accept_section_holds_the_recommended_defaults():
    a = SPEC["accept"]
    assert (a["valid_rate_min"], a["quality_mean_min"], a["quality_low_score"], a["quality_low_max"]) == (
        0.95, 3.5, 2, 0.10)
    assert (a["kappa_min"], a["within_one_min"], a["repeats"], a["calibration_repeats"]) == (0.6, 0.8, 1, 3)


# --- şablonlar (teslim notları 3 ve 7) ---

@pytest.mark.parametrize("name", list(pc.TEMPLATES))
def test_templates_follow_the_template_rules_and_reopen(name):
    data = pc.build_template(name)
    assert pc.template_findings(data) == []
    prs = Presentation(io.BytesIO(data))
    assert len(prs.slides) == 0 and len(prs.slide_layouts) == 11
    assert (prs.slide_width, prs.slide_height) == (12192000, 6858000)               # 16:9
    assert {pc.role_of(layout) for layout in prs.slide_layouts} >= set(pc.ROLES)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
    # Teslim notu 7: varsayılan şablonun bu iki bölümü var; SM izin listesinde değilse SM adım 15'te reddedilir
    assert all(part in names for part in pc.DEFAULT_PARTS)
    assert not [n for n in names if any(m in n.lower() for m in ("vba", "activex", "oleobject", "embeddings"))]


@pytest.mark.parametrize("name", list(pc.TEMPLATES))
def test_layout_boxes_are_inside_and_horizontally_centered(name):
    """Teslim notu 3: 16:9'da yerleşim kutuları 4:3 konumunda kalmaz; her yerleşimin kutuları slayt içinde ve sağ /
    sol boşluk farkı ≤ slayt genişliğinin %5'i."""
    prs = Presentation(io.BytesIO(pc.build_template(name)))
    width, height = prs.slide_width, prs.slide_height
    for layout in prs.slide_layouts:
        boxes = [(p.left, p.top, p.left + p.width, p.top + p.height) for p in layout.placeholders]
        left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
        right, bottom = max(b[2] for b in boxes), max(b[3] for b in boxes)
        assert left >= 0 and top >= 0 and right <= width and bottom <= height, layout.name
        assert abs(left - (width - right)) <= 0.05 * width, layout.name


def test_widened_slide_without_scaled_boxes_is_red():
    prs = Presentation()
    prs.slide_width = 12192000                       # kutular 4:3'te kalır
    buf = io.BytesIO()
    prs.save(buf)
    assert any("ortalı değil" in f for f in pc.template_findings(buf.getvalue()))


def test_two_templates_differ_only_in_theme_colors_and_fonts():
    a, b = (pc.build_template(n) for n in sorted(pc.TEMPLATES))
    with zipfile.ZipFile(io.BytesIO(a)) as za, zipfile.ZipFile(io.BytesIO(b)) as zb:
        assert za.namelist() == zb.namelist()
        assert [n for n in za.namelist() if za.read(n) != zb.read(n)] == ["ppt/theme/theme1.xml"]
    assert pc.theme_without_schemes(a) == pc.theme_without_schemes(b)
    colors, fonts = pc.theme_schemes(a)
    assert b'val="1F3864"' in colors and b'typeface="Georgia"' in fonts and b'typeface="Verdana"' in fonts
    assert pc.theme_schemes(a) != pc.theme_schemes(b)


def test_theme_parser_does_not_resolve_entities(tmp_path):
    """SM security koşul 2: tema XML'i stdlib ElementTree (expat) ile; dış varlık çözülmez, girdi reddedilir (XXE
    yok)."""
    secret = tmp_path / "gizli.txt"
    secret.write_text("GIZLI-ICERIK", encoding="utf-8")
    data = pc.build_template("kurum-yesil")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        part = pc.theme_part(z)
        theme = z.read(part)
    head, _, body = theme.partition(b"?>")
    evil = (head + b"?>" + f'<!DOCTYPE t [<!ENTITY x SYSTEM "file://{secret}">]>'.encode()
            + body.replace(b"</a:theme>", b"<a:custClrLst><a:custClr name='n'>&x;</a:custClr></a:custClrLst>"
                           b"</a:theme>", 1))
    assert b"&x;" in evil
    with pytest.raises(ET.ParseError, match="undefined entity"):
        pc.themed(pc.replace_part(data, part, evil), pc.TEMPLATES["kurum-lacivert"])


def test_written_theme_keeps_its_namespace_prefixes():
    """stdlib yazıcısı özgün önekleri korur (`ns0:` yok); paket python-pptx ile açılır."""
    data = pc.build_template("kurum-lacivert")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        theme = z.read(pc.theme_part(z))
    assert theme.startswith(b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>')
    assert b"<a:theme " in theme and b"ns0:" not in theme
    assert len(Presentation(io.BytesIO(data)).slide_layouts) == 11


@pytest.mark.parametrize(("breaks", "finding"), [
    (lambda prs: prs.slides.add_slide(prs.slide_layouts[6]), "slayt var"),
    (lambda prs: prs.slide_layouts.remove(prs.slide_layouts[5]), "yerleşim rolü yok: title_only"),
])
def test_template_rule_red_examples(breaks, finding):
    prs = Presentation(io.BytesIO(TEMPLATE))
    breaks(prs)
    buf = io.BytesIO()
    prs.save(buf)
    found = pc.template_findings(buf.getvalue())
    assert any(finding in f for f in found)


def test_macro_and_external_relation_in_template_are_red():
    with zipfile.ZipFile(io.BytesIO(TEMPLATE)) as z:
        rels = z.read("ppt/slideMasters/_rels/slideMaster1.xml.rels")
    external = rels.replace(b"</Relationships>", b'<Relationship Id="rId99" Type="http://schemas.openxmlformats.org/'
                            b'officeDocument/2006/relationships/hyperlink" Target="http://x" TargetMode="External"/>'
                            b"</Relationships>")
    found = pc.template_findings(pc.replace_part(TEMPLATE, "ppt/slideMasters/_rels/slideMaster1.xml.rels", external))
    assert any("dış ilişki" in f for f in found)
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(TEMPLATE)) as src, zipfile.ZipFile(buf, "w") as dst:
        for info in src.infolist():
            dst.writestr(info, src.read(info.filename))
        dst.writestr("ppt/vbaProject.bin", b"\0")
    assert any("vbaproject" in f.lower() for f in pc.template_findings(buf.getvalue()))


# --- deste denetimi ---

def _png(color: str) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), color).save(buf, format="PNG")
    return buf.getvalue()


def _deck(*, values=None, chart_picture=False, logo=True, body="Marmara'da kapasiteyi artır\nEge'de bayi ağını büyüt",
          extra=None) -> bytes:
    """İyi deste: kapak (logo), yalnız başlık + yerel grafik, başlık + içerik, bölüm. `extra(prs)` tek bozma."""
    prs = Presentation(io.BytesIO(TEMPLATE))
    width = prs.slide_width
    cover = prs.slides.add_slide(prs.slide_layouts[0])
    cover.shapes.title.text = "Çeyreklik satış özeti"
    cover.placeholders[1].text = "Yönetim kurulu, Ocak 2027"
    if logo:
        cover.shapes.add_picture(io.BytesIO(LOGO), width - 2438400, 228600, 1828800, 609600)
    graph = prs.slides.add_slide(prs.slide_layouts[5])
    graph.shapes.title.text = "Bölgelere göre satış"
    want = ENTRY["expect"]["chart"]
    if chart_picture:
        graph.shapes.add_picture(io.BytesIO(_png("#336699")), 609600, 1600200, 10972800, 4525963)
    else:
        data = CategoryChartData()
        data.categories = want["categories"]
        for s in want["series"]:
            data.add_series(s["name"], (values or {}).get(s["name"], s["values"]))
        graph.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, 609600, 1600200, 10972800, 4525963, data)
    advice = prs.slides.add_slide(prs.slide_layouts[1])
    advice.shapes.title.text = "Öneriler"
    advice.placeholders[1].text = body
    end = prs.slides.add_slide(prs.slide_layouts[2])
    end.shapes.title.text = "Sonuç"
    end.placeholders[1].text = "Marmara büyümeyi sürüklüyor"
    if extra:
        extra(prs)
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def _check(data, expect=None):
    return pc.check_deck(data, template=TEMPLATE, logo=LOGO, expect=expect or ENTRY["expect"],
                         forbidden=ENTRY["forbidden"])


def _failing(checks):
    return {c.name for c in checks if not c.ok}


def test_good_deck_passes_every_criterion():
    checks = _check(_deck())
    assert [c.name for c in checks] == list(pc.CRITERIA)
    assert _failing(checks) == set() and pc.valid(checks)


def _rewrite(data: bytes, part: str, change) -> bytes:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return pc.replace_part(data, part, change(z.read(part)))


def _formula(data: bytes) -> bytes:
    def sheet(book: bytes) -> bytes:
        return _rewrite(book, SHEET, lambda xml: xml.replace(b'<c r="B2" s="1"><v>', b'<c r="B2" s="1"><f>1+1</f><v>',
                                                             1))
    return _rewrite(data, EMBEDDED, sheet)


def _default_theme(data: bytes) -> bytes:
    buf = io.BytesIO()
    Presentation().save(buf)
    with zipfile.ZipFile(buf) as z:
        plain = z.read(pc.theme_part(z))
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        part = pc.theme_part(z)
    return pc.replace_part(data, part, plain)


def _push_right(prs):
    prs.slides[3].shapes.add_shape(MSO_SHAPE.RECTANGLE, prs.slide_width - 100000, 228600, 500000, 300000)


def _cover_title(prs):
    title = prs.slides[3].shapes.title
    prs.slides[3].shapes.add_textbox(title.left, title.top, title.width // 2, title.height).text_frame.text = "Taslak"


@pytest.mark.parametrize(("criterion", "data"), [
    ("template", lambda: _default_theme(_deck())),                                  # şablonsuz tema (zipfile)
    ("logo", lambda: _deck(logo=False)),
    ("chart", lambda: _deck(chart_picture=True)),                                  # resim olarak grafik
    ("chart", lambda: _deck(values={"Ege": [310, 330, 365, 400]})),                # yanlış seri değeri
    ("no_formula", lambda: _formula(_deck())),                                     # gömülü Excel'de <f> (zipfile)
    ("bounds", lambda: _deck(extra=_push_right)),                                   # sınır dışı şekil
    ("overlap", lambda: _deck(extra=_cover_title)),                                 # çakışan metin kutusu
    ("empty_placeholder", lambda: _deck(body="")),                                  # boş yer tutucu
    ("forbidden", lambda: _deck(body="Lorem ipsum dolor sit amet")),
], ids=["sablonsuz-tema", "logo-yok", "resim-grafik", "yanlis-seri", "excel-formul", "sinir-disi", "cakisma",
        "bos-yer-tutucu", "yasak-icerik"])
def test_each_broken_deck_fails_exactly_its_criterion(criterion, data):
    checks = _check(data())
    assert _failing(checks) == {criterion}, [c for c in checks if not c.ok]
    assert not pc.valid(checks)


def test_theme_without_schemes_is_a_row_not_a_crash():
    """Temada renk / yazı tipi şeması yoksa deste denetimi çökmez, `opens` satırı verir."""
    def strip(xml: bytes) -> bytes:
        root = ET.fromstring(xml)
        elements = root.find("a:themeElements", {"a": pc.A})
        elements.remove(elements.find("a:clrScheme", {"a": pc.A}))
        return ET.tostring(root)
    deck = _deck()
    with zipfile.ZipFile(io.BytesIO(deck)) as z:
        part = pc.theme_part(z)
    checks = _check(_rewrite(deck, part, strip))
    assert [(c.name, c.ok, c.detail) for c in checks] == [("opens", False, "KeyError")] and not pc.valid(checks)


def test_slide_count_outside_the_range_is_red():
    checks = _check(_deck(), {**ENTRY["expect"], "slides": [5, 7]})
    assert _failing(checks) == {"slide_count"} and not pc.valid(checks)


@pytest.mark.parametrize("data", [
    lambda: _deck()[: len(_deck()) // 2],                                          # açılmayan paket (kesik zip)
    lambda: _without(_deck(), "ppt/presentation.xml"),                             # ana bölümü silinmiş paket
], ids=["kesik", "ana-bolum-yok"])
def test_package_that_does_not_open_is_invalid(data):
    checks = _check(data())
    assert [(c.name, c.ok) for c in checks] == [("opens", False)] and not pc.valid(checks)


def _without(data: bytes, part: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(buf, "w") as dst:
        for info in src.infolist():
            if info.filename != part:
                dst.writestr(info, src.read(info.filename))
    return buf.getvalue()


def test_formula_like_chart_label_lands_as_formula_in_the_embedded_sheet():
    """Plan deneme c: `=` ile başlayan kategori XlsxWriter ile gömülü Excel'e `<f>` olarak yazılır — denetim yakalar."""
    def formula_category(prs):
        data = CategoryChartData()
        data.categories = ["=HYPERLINK(\"http://x\")", "b"]
        data.add_series("S", (1, 2))
        prs.slides[3].shapes.add_chart(XL_CHART_TYPE.PIE, 609600, 4000000, 2000000, 1500000, data)
    assert pc.formula_sheets(_deck(extra=formula_category))
    assert pc.formula_sheets(_deck()) == []


def test_chart_family_names():
    assert [pc.chart_family(n) for n in ("COLUMN_CLUSTERED", "BAR_STACKED", "LINE_MARKERS", "THREE_D_PIE",
                                         "DOUGHNUT")] == ["column", "bar", "line", "pie", None]


# --- konu, yargıç girdisi ---

def test_topics_and_outline_for_the_text_judge():
    deck = _deck()
    assert pc.topics_found(deck, ENTRY["expect"]["topics"]) == [True, True, True, True]
    text = pc.outline(deck)
    assert "## Slayt 2 (Title Only)" in text and "[grafik column] Marmara: 420, 455, 470, 510" in text
    assert "kurum-lacivert" not in text and "[resim]" in text
    prompt = pc.judge_prompt(runner.judge_template()[0], ENTRY["request"], text)
    assert ENTRY["request"] in prompt and "Bölgelere göre satış" in prompt
    assert "kurum-" not in prompt and "valid" not in prompt and "{" in prompt


def test_judge_scores_are_read_or_unmeasured():
    full = '{"scores": {"relevance": 4, "flow": 3, "density": 5, "hierarchy": 2, "chart_fit": 1}}'
    assert pc.parse_scores(f"Puanlar: {full}") == {"relevance": 4, "flow": 3, "density": 5, "hierarchy": 2,
                                                   "chart_fit": 1}
    assert pc.parse_scores(full.replace('"chart_fit": 1', '"chart_fit": 6')) is None          # aralık dışı
    assert pc.parse_scores(full.replace(', "chart_fit": 1', "")) is None                      # eksik boyut
    assert pc.parse_scores(full.replace("4", "4.5")) is None                                   # tam sayı değil
    assert pc.parse_scores("puanlayamıyorum") is None


# --- kalibrasyon ve kapı ---

def _scores(*values):
    return dict(zip(pc.DIMENSIONS, values, strict=True))


def _deck_labels(pairs, consensus=()):
    decks = [f"d{i}" for i in range(len(pairs))]
    split = ag.split(decks, 1, 0.4)
    rows = [{"deck": d, "rater": r, "split": split[d], "scores": s, "date": "2026-12-18"}
            for d, (a, b) in zip(decks, pairs, strict=True) for r, s in (("p1", a), ("p2", b))]
    return {"seed": 1, "tune_share": 0.4, "run": None, "labels": rows, "consensus": list(consensus)}, split


def test_shipped_labels_file_is_valid_and_empty():
    labels = runner.load_labels()
    assert labels["labels"] == [] and labels["consensus"] == [] and labels["tune_share"] == 0.4


def test_labels_reject_wrong_split_single_rater_and_open_gap():
    good, _ = _deck_labels([(_scores(4, 4, 4, 4, 4), _scores(4, 3, 4, 4, 5))])
    pc.validate_labels(good)
    wrong = {**good, "labels": [{**good["labels"][0], "split": "x"}, good["labels"][1]]}
    with pytest.raises(ValueError, match="bölmesi"):
        pc.validate_labels(wrong)
    with pytest.raises(ValueError, match="iki farklı"):
        pc.validate_labels({**good, "labels": good["labels"][:1]})
    gap, _ = _deck_labels([(_scores(5, 4, 4, 4, 4), _scores(2, 4, 4, 4, 4))])
    with pytest.raises(ValueError, match="uzlaşma"):
        pc.validate_labels(gap)
    resolved = [{"deck": "d0", "rater": r, "scores": _scores(4, 4, 4, 4, 4), "date": "2026-12-18"} for r in ("p1", "p2")]
    pc.validate_labels({**gap, "consensus": resolved})


def test_calibration_per_dimension_on_test_split_with_consensus():
    pairs = [(_scores(v, v, 3, w, 5), _scores(v, v, 3, w, 4)) for v, w in
             [(1, 2), (2, 3), (3, 4), (4, 5), (5, 1), (2, 2), (4, 4), (3, 3), (1, 1), (5, 5)]]
    labels, split = _deck_labels(pairs)
    judged = {f"d{i}": a for i, (a, _) in enumerate(pairs)}
    judged["d0"] = None                                                         # okunamayan yargı
    c = pc.calibration(labels, judged, 0.6, 0.8)
    tests = [d for d in split if split[d] == ag.TEST]
    assert c["decks"] == len(tests) == 6 and c["unread"] == int(split["d0"] == ag.TEST)
    assert c["inter"]["relevance"] == 1.0 and c["inter"]["density"] is None                 # sabit 3: tanımsız
    assert "relevance" in c["gated"] and "density" not in c["gated"] and "chart_fit" not in c["gated"]
    assert c["within_one"] == 1.0 and c["within_ok"]


def test_calibration_consensus_path_uses_original_for_inter_and_rescored_for_judge():
    """Teslim notu 2: ≥ 2 ayrışan deste uzlaşmayla yeniden puanlanır; insanlar arası kappa özgün puanla, yargıç–insan
    kappası ve ±1 uyumu uzlaşılmış puanla."""
    pairs = [(_scores(v, v, 3, w, 5), _scores(v, v, 3, w, 4)) for v, w in
             [(1, 2), (2, 3), (3, 4), (4, 5), (5, 1), (2, 2), (4, 4), (3, 3), (1, 1), (5, 5)]]
    decks = [f"d{i}" for i in range(len(pairs))]
    split = ag.split(decks, 1, 0.4)
    target = next(d for d in decks if split[d] == ag.TEST and pairs[decks.index(d)][0]["relevance"] <= 3)
    k = decks.index(target)
    low = pairs[k][0]["relevance"]
    pairs[k] = (pairs[k][0], {**pairs[k][1], "relevance": low + 2})              # ≥ 2 ayrışma
    agreed = {**pairs[k][0], "relevance": low + 1}
    consensus = [{"deck": target, "rater": r, "scores": agreed, "date": "2026-12-18"} for r in ("p1", "p2")]
    labels, _ = _deck_labels(pairs, consensus)
    pc.validate_labels(labels)
    judged = {d: dict(pairs[i][0]) for i, d in enumerate(decks)}
    judged[target] = agreed                                                     # yargıç uzlaşılmış puanı verdi
    c = pc.calibration(labels, judged, 0.6, 0.8)
    tests = [d for d in decks if split[d] == ag.TEST]
    original = [[pairs[decks.index(d)][r]["relevance"] for d in tests] for r in (0, 1)]
    rescored = [[(agreed if d == target else pairs[decks.index(d)][r])["relevance"] for d in tests] for r in (0, 1)]
    machine = [judged[d]["relevance"] for d in tests]
    assert c["inter"]["relevance"] == ag.quadratic_kappa(*original) != ag.quadratic_kappa(*rescored)
    assert c["judge"]["relevance"] == ag.judge_kappa(machine, rescored) != ag.judge_kappa(machine, original)
    human = [sum(sum((agreed if d == target else pairs[decks.index(d)][r])[x] for x in pc.DIMENSIONS)
                 for r in (0, 1)) / (2 * len(pc.DIMENSIONS)) for d in tests]
    assert c["within_one"] == ag.within_one([sum(judged[d].values()) / len(pc.DIMENSIONS) for d in tests], human)


def test_quality_is_info_without_calibrated_dimensions_and_gate_with_them():
    accept = SPEC["accept"]
    rows = [{"valid": True, "scores": _scores(4, 4, 4, 4, 4)}] * 19 + [{"valid": False, "scores": _scores(1, 1, 1, 1,
                                                                                                         1)}]
    info = pc.gates(accept, rows, None)
    assert info[0][1] is True and "19/20" in info[0][2]                          # %95 ≥ %95
    assert len(info) == 2 and info[1][1] is None and "bilgi" in info[1][0]
    gated = pc.gates(accept, rows, {"gated": ["flow", "density"]})
    assert [g[1] for g in gated] == [True, True, True]                           # ortalama 3,85; düşük %5
    worse = rows[:17] + [{"valid": False, "scores": _scores(1, 1, 1, 1, 1)}] * 3
    low = pc.gates(accept, worse, {"gated": ["flow"]})
    assert [g[1] for g in low] == [False, True, False]                           # %85; ortalama 3,55; düşük %15
    assert pc.gates(accept, [{"valid": None, "scores": None}], None)[0][1] is None  # ölçülemedi


# --- kuru koşu ---

def _no_network(monkeypatch):
    def blocked(*a, **k):
        raise AssertionError("kuru koşu ağ açtı")
    monkeypatch.setattr(socket, "socket", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)


def test_dry_run_returns_zero_without_network(monkeypatch, capsys):
    _no_network(monkeypatch)
    assert runner.main(["--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "40 öğe (20 istek × 2 şablon" in out and "Matris:" in out
    assert out.count("kurallara uyar") == 2 and "SM doğrulayıcısıyla sınanmadı, SM adım 15'te sınanır" in out
    assert "motor bağlaması bekliyor" in out


def test_real_run_waits_for_the_engine_binding(monkeypatch):
    _no_network(monkeypatch)
    assert runner.main([]) == 2
