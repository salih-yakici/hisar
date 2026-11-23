"""PDF: pdfplumber — metin + tablo (ADR-017). Taranmış PDF açık hata (md. 4).

Satırlar düzen ipuçlarıyla `structure`'a verilir (docs/06 › Ayrıştırma):
- paragraf başı: sol kenardan girinti ya da belirgin satır aralığı
- kısa satır: sağ kenara ulaşmıyor (kenar başlığı adayı)
- üst/alt bilgi: sayfa numarası ve sayfaların çoğunda tekrar eden kenar satırları atılır
- dipnot: satır başındaki küçük üst simge rakamla başlar, sayfa sonuna kadar sürer; gövdedeki üst simge
  dipnot işaretleri ("tedbirler²") metinden çıkarılır
"""
from __future__ import annotations

import io
import itertools
import re
import statistics
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from modules.knowledge.domain.documents.blocks import ParsedDocument, ParseError, Table
from modules.knowledge.domain.documents.parsers.headings import MAX_HEADING_CHARS
from modules.knowledge.domain.documents.parsers.structure import Item, Line, structure

if TYPE_CHECKING:                  # pdfplumber yalnızca ayrıştırırken içe aktarılır (`_open`)
    from pdfplumber.page import Page
    from pdfplumber.pdf import PDF

LARGE_FONT_RATIO = 1.2       # gövde yazısının 1,2 katı ve kısa satır → başlık
SUPERSCRIPT_RATIO = 0.8      # gövdenin %80'inden küçük karakter: üst simge (dipnot işareti)
EDGE_ZONE = 0.07             # sayfanın üst/alt %7'si: üst/alt bilgi bölgesi
INDENT_PT = 6
PARAGRAPH_GAP_RATIO = 1.6
SAME_LINE_PT = 4             # üst ya da alt kenarı bu kadar yakın karakter aynı satırda
FOOTNOTE_MARK_PT = 6         # dipnot işareti satırla bu kadar hizalı
_PAGE_NUMBER = re.compile(r"^(?:sayfa|page|s\.)?\s*[-–(]?\s*\d{1,4}"
                          r"\s*(?:[/]\s*\d{1,4}|(?:de|den|of)\s*\d{1,4})?\s*[-–)]?$",
                          re.IGNORECASE)


@dataclass
class _Line:
    text: str
    page: int
    top: float
    bottom: float
    x0: float
    x1: float
    size: float
    footnote: bool = False
    footnote_start: bool = False
    footnote_id: str | None = None
    refs: tuple[str, ...] = ()


def _outside(bbox: tuple[float, float, float, float]) -> Callable[[dict[str, Any]], bool]:
    x0, top, x1, bottom = bbox

    def keep(obj: dict[str, Any]) -> bool:
        cx, cy = (obj["x0"] + obj["x1"]) / 2, (obj["top"] + obj["bottom"]) / 2
        return not (x0 <= cx <= x1 and top <= cy <= bottom)
    return keep


def _open(data: bytes) -> PDF:
    import pdfplumber
    from pdfminer.pdfdocument import PDFEncryptionError, PDFPasswordIncorrect
    from pdfplumber.utils.exceptions import PdfminerException

    try:
        return pdfplumber.open(io.BytesIO(data))
    except (PDFPasswordIncorrect, PDFEncryptionError):
        raise ParseError("encrypted_document") from None
    except PdfminerException as exc:
        if isinstance(exc.args[0] if exc.args else None, (PDFPasswordIncorrect, PDFEncryptionError)):
            raise ParseError("encrypted_document") from None
        raise ParseError("parse_failed", type(exc).__name__) from None
    except Exception as exc:          # pdfplumber çeşitli tür fırlatır; özgün hata nedeni olarak bağlı
        raise ParseError("parse_failed", type(exc).__name__) from exc


def parse(data: bytes) -> ParsedDocument:
    pdf = _open(data)
    with pdf:
        sizes = [ch["size"] for page in pdf.pages for ch in page.chars if ch["text"].strip()]
        has_images = any(page.images for page in pdf.pages)
        if not sizes:
            raise ParseError("scanned_pdf" if has_images else "empty_document")
        body = statistics.median(sizes)
        heights: dict[int, float] = {}
        lines: list[_Line] = []
        tables: list[tuple[int, float, Table]] = []
        for number, page in enumerate(pdf.pages, start=1):
            heights[number] = float(page.height)
            found = page.find_tables()
            text_page = page
            for t in found:
                text_page = text_page.filter(_outside(t.bbox))
            lines.extend(_page_lines(text_page, number, body))
            for t in found:
                rows = tuple(tuple((c or "").strip() for c in row) for row in t.extract() if row)
                if rows:
                    tables.append((number, t.bbox[1], Table(rows, page=number)))
        page_count = len(pdf.pages)

    lines = _drop_edges(lines, heights, page_count)
    return ParsedDocument(structure(_items(lines, tables, body)), page_count=page_count)


def _page_lines(page: Page, number: int, body: float) -> list[_Line]:
    small = body * SUPERSCRIPT_RATIO
    chars = [c for c in page.chars if c["text"].strip()]
    normal = [c for c in chars if c["size"] >= small]
    # Küçük rakam: satır başındaysa dipnot başlangıcı, satır içindeyse gövdedeki dipnot işareti
    digits = [c for c in chars if c["size"] < small and c["text"].isdigit()]
    markers: list[tuple[float, str]] = []
    refs: list[tuple[float, str]] = []
    for c in digits:
        on_line = [n for n in normal if abs(n["top"] - c["top"]) < SAME_LINE_PT
                   or abs(n["bottom"] - c["bottom"]) < SAME_LINE_PT]
        (refs if any(n["x1"] <= c["x0"] + 0.5 for n in on_line) else markers).append((c["top"], c["text"]))
    clean = page.filter(lambda o: o.get("object_type") != "char" or o.get("size", body) >= small)
    out: list[_Line] = []
    for line in clean.extract_text_lines(return_chars=True):
        text = line["text"].strip()
        if not text:
            continue
        line_sizes = [c["size"] for c in line["chars"] if c["text"].strip()] or [body]
        line_refs = tuple(d for top, d in refs if line["top"] - 6 <= top <= line["bottom"])
        out.append(_Line(text, number, line["top"], line["bottom"], line["x0"], line["x1"],
                         statistics.fmean(line_sizes), refs=line_refs))
    if markers:
        first = min(top for top, _ in markers)
        for ln in out:
            if ln.top >= first - 4:
                ln.footnote = True
                mark = next((d for top, d in markers if abs(ln.top - top) < FOOTNOTE_MARK_PT), None)
                ln.footnote_start, ln.footnote_id = mark is not None, mark
    return out


def _drop_edges(lines: list[_Line], heights: dict[int, float], page_count: int) -> list[_Line]:
    """Sayfa numaraları ve sayfaların çoğunda tekrar eden üst/alt bilgi satırları."""
    def in_edge(ln: _Line) -> bool:
        h = heights[ln.page]
        return ln.top < h * EDGE_ZONE or ln.bottom > h * (1 - EDGE_ZONE)

    def shape(text: str) -> str:
        return re.sub(r"\d+", "#", text.casefold())

    repeated = Counter(shape(ln.text) for ln in lines if in_edge(ln))
    threshold = max(2, page_count // 2)
    return [ln for ln in lines
            if not (in_edge(ln) and (_PAGE_NUMBER.match(ln.text) or repeated[shape(ln.text)] >= threshold))]


def _items(lines: list[_Line], tables: list[tuple[int, float, Table]], body: float) -> list[Item]:
    main = [ln for ln in lines if not ln.footnote]
    # Sol kenar: alt %10'luk dilim (en sık konum değil — girintili satırı çok olan sayfada yanılırdı)
    lefts = sorted(round(ln.x0) for ln in main)
    left = lefts[int(len(lefts) * 0.1)] if lefts else 0
    rights = sorted(ln.x1 for ln in main)
    right = rights[int(len(rights) * 0.9)] if rights else 0
    gaps = [b.top - a.top for a, b in itertools.pairwise(main) if a.page == b.page and b.top > a.top]
    spacing = statistics.median(gaps) if gaps else 0

    items: list[tuple[int, float, Item]] = []
    prev: _Line | None = None
    for ln in lines:
        level = None
        if not ln.footnote and ln.size >= body * LARGE_FONT_RATIO and len(ln.text) <= MAX_HEADING_CHARS:
            level = 1 if ln.size >= body * 1.6 else 2
        gap = ln.top - prev.top if prev and prev.page == ln.page and not prev.footnote else 0
        starts = ln.x0 > left + INDENT_PT or (spacing > 0 and gap > spacing * PARAGRAPH_GAP_RATIO)
        items.append((ln.page, ln.top, Line(ln.text, ln.page, starts_paragraph=starts,
                                            short=ln.x1 < right - 30 if right else True, font_level=level,
                                            footnote=ln.footnote, footnote_start=ln.footnote_start,
                                            footnote_id=ln.footnote_id, refs=ln.refs)))
        if not ln.footnote:
            prev = ln
    items.extend((page, top, table) for page, top, table in tables)
    return [item for _, _, item in sorted(items, key=lambda it: (it[0], it[1]))]
