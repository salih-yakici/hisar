"""Uzun/karmaşık doküman ayrıştırma (docs/06 › Ayrıştırma): Türkçe cümle bölme, mevzuat yapısı, PDF düzeni."""
import pytest

from modules.knowledge.domain.chunking import MAX_TOKENS, chunk, estimate_tokens
from modules.knowledge.domain.documents.blocks import Heading, Paragraph, Table
from modules.knowledge.domain.documents.parsers import parse
from modules.knowledge.domain.documents.parsers.structure import Line, structure
from modules.knowledge.domain.documents.types import DocType
from modules.knowledge.domain.sentences import split_sentences
from tests.modules.knowledge.pdf_builder import text_pdf


# --- cümle bölme --------------------------------------------------------------------------------
@pytest.mark.parametrize(("text", "expected"), [
    ("Birinci cümle. İkinci cümle! Üçüncü mü? Evet.", ["Birinci cümle.", "İkinci cümle!", "Üçüncü mü?", "Evet."]),
    ("Danıştay 13. Dairesinin kararı var. Sonra", ["Danıştay 13. Dairesinin kararı var.", "Sonra"]),
    ("08/08/2019-30856 R.G./28. md. ile değişti. Yeni cümle.", ["08/08/2019-30856 R.G./28. md. ile değişti.",
                                                               "Yeni cümle."]),
    ("Taş, kum vb. Malzemeler dahil.", ["Taş, kum vb. Malzemeler dahil."]),
    ("Dr. Ayşe Yılmaz ve A. Kaya imzaladı. Bitti.", ["Dr. Ayşe Yılmaz ve A. Kaya imzaladı.", "Bitti."]),
    ("ABC Ltd. Şti. ile sözleşme yapıldı.", ["ABC Ltd. Şti. ile sözleşme yapıldı."]),
    ("Oran %3.5 olarak uygulanır. Ceza ayrıca kesilir.", ["Oran %3.5 olarak uygulanır.", "Ceza ayrıca kesilir."]),
    ("Aşağıdakilerdir: a) bir; b) iki.", ["Aşağıdakilerdir: a) bir; b) iki."]),    # : ve ; cümle sonu değil
])
def test_turkish_sentence_split(text, expected):
    assert split_sentences(text) == expected


def test_overlong_sentence_splits_at_clause_then_word_never_mid_word():
    clause = "yüklenici sözleşmede belirtilen yükümlülükleri eksiksiz yerine getirmekle sorumludur"
    text = "; ".join([clause] * 80) + "."                                 # tek dev cümle
    chunks = chunk([Heading(2, "Madde 1"), Paragraph(text)])
    assert len(chunks) > 1 and all(estimate_tokens(c.content) <= MAX_TOKENS + 120 for c in chunks)
    words = set(clause.split()) | {w + ";" for w in clause.split()} | {"sorumludur."}
    assert all(set(c.content.replace("\n\n", " ").split()) <= words for c in chunks)   # kelime bölünmedi


# --- yapı ---------------------------------------------------------------------------------------
def _lines(*specs):
    return [Line(t, page=p, starts_paragraph=s) for t, p, s in specs]


def test_legal_structure_titles_articles_and_markers():
    blocks = structure(_lines(
        ("EK-8", 1, True), ("YAPIM İŞLERİ GENEL ŞARTNAMESİ", 1, False),
        ("BİRİNCİ BÖLÜM", 1, True), ("Genel Hükümler", 1, True),
        ("Amaç", 1, True),
        ("Madde 1 - (1) Bu Şartname genel esasları belirlemek", 1, True), ("amacıyla hazırlanmıştır.", 1, False),
        ("Yüklenicinin ortak girişim olması halinde ölüm, iflas, ağır hastalık veya", 1, True),
        ("mahkumiyet", 1, False),
        ("Madde 50- (1) Ortaklardan birinin ölümü sözleşmeye engel olmaz.", 1, True),
        ("(2) Pilot ortak dışındakiler sorumluluğu üstlenir:", 1, True),
        ("a) teminat dahil,", 2, False), ("b) iş dahil.", 2, False),
        ("(Değişik başlık: 08/08/2019-30856 R.G./28. md.)", 2, True),
        ("Fiyatın tespiti", 2, True),
        ("Madde 22 –(Değişik: RG-16/7/2011) (1) Yeni fiyat birlikte tespit edilir.", 2, True),
    ))
    headings = [(b.level, b.text) for b in blocks if isinstance(b, Heading)]
    assert headings == [
        (1, "EK-8 — YAPIM İŞLERİ GENEL ŞARTNAMESİ"),
        (1, "BİRİNCİ BÖLÜM — Genel Hükümler"),
        (2, "Madde 1 — Amaç"),
        (2, "Madde 50 — Yüklenicinin ortak girişim olması halinde ölüm, iflas, ağır hastalık veya mahkumiyet"),
        (2, "Madde 22 — Fiyatın tespiti"),
    ]
    paras = [b.text for b in blocks if isinstance(b, Paragraph)]
    assert paras[0] == "(1) Bu Şartname genel esasları belirlemek\namacıyla hazırlanmıştır."
    assert paras[2:5] == ["(2) Pilot ortak dışındakiler sorumluluğu üstlenir:", "a) teminat dahil,", "b) iş dahil."]
    assert paras[5].startswith("(Değişik başlık:") and "(1) Yeni fiyat" in paras[5]   # not gövdede, başlıkta değil


def test_inline_article_title_and_continuation_across_pages():
    blocks = structure([
        Line("Madde 12 Ödeme", 1, True),
        Line("Ücret her ayın son iş günü ödenir ve geciken", 1, True),
        Line("ödemeye faiz işler.", 2, False),                       # sayfa geçişi paragrafı bölmez
    ])
    assert blocks == [Heading(2, "Madde 12 Ödeme", page=1),
                      Paragraph("Ücret her ayın son iş günü ödenir ve geciken\nödemeye faiz işler.", page=1, page_to=2)]


def test_footnote_goes_after_referencing_block_not_into_open_paragraph():
    blocks = structure([
        Line("Sağlık tedbirleri", 1, True, refs=("2",)),
        Line("Madde 35 - (1) Yüklenici tedbir alır.", 1, True),
        Line("Kazalar", 1, True),
        Line("Madde 36 - (1) Kazalarda tedavi giderleri", 1, True),
        Line("2 Başlık 2016 yılında değiştirildi.", 1, footnote=True, footnote_start=True, footnote_id="2"),
        Line("yükleniciye aittir.", 2, False),
        Line("Tablo öncesi.", 2, True), Table((("A", "B"),), page=2),
    ])
    expected = [(Heading, "Madde 35 — Sağlık"), (Paragraph, "Dipnot: 2 Başlık"), (Paragraph, "(1) Yüklenici"),
                (Heading, "Madde 36 — Kazalar"), (Paragraph, "(1) Kazalarda"), (Paragraph, "Tablo öncesi"),
                (Table, "")]
    assert len(blocks) == len(expected)
    assert all(isinstance(b, kind) and getattr(b, "text", "").startswith(prefix)
               for b, (kind, prefix) in zip(blocks, expected, strict=True))


def test_text_parser_uses_same_rules():
    text = "Tanımlar\n\nMadde 4 - (1) Bu sözleşmede geçen terimler şunlardır.\n(2) Gün: takvim günüdür.\n"
    blocks = parse(DocType.TEXT, text.encode()).blocks
    assert blocks[0] == Heading(2, "Madde 4 — Tanımlar")
    assert [b.text for b in blocks[1:]] == ["(1) Bu sözleşmede geçen terimler şunlardır.", "(2) Gün: takvim günüdür."]


# --- PDF düzeni ----------------------------------------------------------------------------------
def test_pdf_layout_page_numbers_headers_indent_and_footnotes():
    header = (9, "ACME Insaat - Gizli", 50, 815)
    page1 = [
        header,
        (11, "Amac", 80),
        (11, "Madde 1 - (1) Bu sartname yapim islerinin yurutulmesinde uygulanacak genel", 80),
        (11, "esaslari belirler ve tum taraflari baglar.", 50),
        (11, "(2) Taraflar yazili bildirim yapar ve her bildirim icin tutanak", 80),
        (11, "duzenlenir; tutanak iki nusha olur.", 50),
        (11, [(11, "Kapsam ve yorum kurallari bu sekilde uygulanir"), (6, "1")], 80),
        (11, "Madde 2 - (1) Bu sartname kamu ihale kanununa tabi idarelerin yaptigi yapim", 80),
        (11, "islerini kapsar ve sozlesme ekleri ile birlikte okunur ve", 50),
        (11, [(6, "1"), (11, " Baslik 2019 yilinda degistirildi.")], 50, 120),
        (11, "1", 300, 40),
    ]
    page2 = [
        header,
        (11, "uygulanir.", 50),
        (11, "2", 300, 40),
    ]
    doc = parse(DocType.PDF, text_pdf([page1, page2]))
    blocks = doc.blocks
    text = " ".join(getattr(b, "text", "") for b in blocks)
    assert "ACME" not in text                                           # tekrar eden üst bilgi atıldı
    headings = [b.text for b in blocks if isinstance(b, Heading)]
    assert headings == ["Madde 1 — Amac", "Madde 2 — Kapsam ve yorum kurallari bu sekilde uygulanir"]
    paras = [b for b in blocks if isinstance(b, Paragraph)]
    assert paras[0].text.startswith("(1) Bu sartname") and paras[0].text.endswith("baglar.")
    assert paras[1].text.startswith("(2) Taraflar")                     # girinti: yeni paragraf
    footnote = next(i for i, b in enumerate(blocks) if b.text.startswith("Dipnot: "))
    assert blocks[footnote - 1] == Heading(2, "Madde 2 — Kapsam ve yorum kurallari bu sekilde uygulanir", page=1)
    last = paras[-1]
    assert last.text.endswith("okunur ve\nuygulanir.") and (last.page, last.page_to) == (1, 2)   # sayfa geçişi
    assert all(ln.strip() not in ("1", "2") for b in paras for ln in b.text.split("\n"))   # sayfa numaraları atıldı
