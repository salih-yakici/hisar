"""Satırlardan yapı çıkarma (PDF ve düz metin ortak): Türk mevzuatı / sözleşme / şartname düzeni.

Ayrıştırıcı satırları düzen ipuçlarıyla verir (girinti, boşluk, sayfa, yazı boyu, dipnot); burada blok
(başlık / paragraf / tablo) dizisine çevrilir. Kurallar (docs/06 › Ayrıştırma):

- "BİRİNCİ BÖLÜM" / "BÖLÜM 4" / "İKİNCİ KISIM" → 1. seviye; ardından gelen kısa satır bölümün adıdır.
- Madde kenar başlığı (bir-iki kısa satır, noktalama ile bitmez) + ardından "Madde N - (1) …" → başlık
  "Madde N — Kenar başlığı", satırın kalanı gövde. "Madde 12 Ödeme" gibi tek satırlık başlık olduğu gibi.
- "(Değişik: …)" gibi değişiklik notları başlığa değil gövdeye gider.
- Yeni paragraf: girinti/boşluk ipucu ya da fıkra/bent işareti ("(2)", "a)", "1)", "•"). Sayfa geçişi
  paragrafı bölmez.
- Dipnotlar gövdeyi bölmez: biriktirilir, içinde bulundukları paragraf bitince ayrı paragraf olarak eklenir.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from modules.knowledge.domain.documents.blocks import Block, Heading, Paragraph, Table
from modules.knowledge.domain.documents.parsers.headings import heading_level

_ORDINAL_SECTION = re.compile(
    r"^(?:\w+\s+)?\w+(?:ıncı|inci|uncu|üncü|INCI|İNCİ|UNCU|ÜNCÜ)\s+(?:BÖLÜM|KISIM|Bölüm|Kısım|KİTAP|Kitap)$")
_ARTICLE = re.compile(r"^((?:GEÇİCİ|Geçici|EK|Ek)\s+)?(MADDE|Madde)\s+(\d+(?:/[A-Za-z])?)\b\s*[-–—.:]?\s*(.*)$")
_MARKER = re.compile(r"^(?:\(\d{1,3}\)|\([a-zçğıöşü]\)|[a-zçğıöşü]\)|\d{1,3}[.)](?=\s)|[•▪●◦\-–]\s)")
_ANNOTATION = re.compile(r"^\((?:Değişik|Ek|Mülga|Yürürlük|İptal|Yeniden düzenleme)\b[^)]*\)\s*$", re.IGNORECASE)
_CLAUSE_END = re.compile(r"[.,;:!?…]['’”\")]*$")
_SENTENCE_END = re.compile(r"[.!?…:]['’”\")]*$")
TITLE_MAX_CHARS = 120
TITLE_MAX_LINES = 3
INLINE_TITLE_MAX = 80        # madde numarasıyla aynı satırdaki başlık


@dataclass(frozen=True)
class Line:
    text: str
    page: int | None = None
    starts_paragraph: bool = False       # girinti, belirgin boşluk ya da (düz metinde) boş satır sonrası
    short: bool = True                   # satır sağ kenara ulaşmıyor (başlık adayı olabilir); bilinmiyorsa True
    font_level: int | None = None        # yazı boyundan başlık seviyesi (PDF)
    footnote: bool = False
    footnote_start: bool = False
    footnote_id: str | None = None       # dipnot satırının işareti ("1")
    refs: tuple[str, ...] = ()           # satırdaki üst simge dipnot işaretleri ("tedbirler²" → ("2",))


Item = Line | Table


def structure(items: Sequence[Item]) -> list[Block]:
    return _Builder().run(items)


class _Builder:
    def __init__(self) -> None:
        self.blocks: list[Block] = []
        self.para: list[Line] = []
        self.pending: list[Line] = []          # madde kenar başlığı adayları
        self.footnotes: list[list[Line]] = []  # bekleyen dipnotlar
        self.ref_blocks: dict[str, Block] = {}  # dipnot işareti → işaretin geçtiği blok
        self.section_name_expected = False
        self.pending_refs: list[str] = []

    def run(self, items: Sequence[Item]) -> list[Block]:
        for item in items:
            if isinstance(item, Table):
                self._close_pending_as_body()
                self._flush_para()
                self.blocks.append(item)
            elif item.footnote:
                self._footnote(item)
            elif item.text.strip():
                if self.footnotes:
                    self._flush_footnotes(only_placed=True)   # yeri bilinenler hemen
                self._line(item)
        self._close_pending_as_body()
        self._flush_para()
        self._flush_footnotes()
        return self.blocks

    # --- satır ---------------------------------------------------------------------------------
    def _line(self, line: Line) -> None:  # noqa: C901 izin (ADR-094): tek geçişli tarayıcı
        text = line.text.strip()

        if _ORDINAL_SECTION.match(text) or line.font_level == 1 or heading_level(text) == 1:
            self._heading_from_pending()
            self._flush_para()
            self.blocks.append(Heading(1, text, page=line.page))
            self.section_name_expected = bool(_ORDINAL_SECTION.match(text) or heading_level(text) == 1)
            return
        if self.section_name_expected:
            self.section_name_expected = False
            if self._title_like(text) and not _ARTICLE.match(text):
                prev = self.blocks[-1]
                assert isinstance(prev, Heading)
                self.blocks[-1] = Heading(prev.level, f"{prev.text} — {text}", page=prev.page)
                return

        article = _ARTICLE.match(text)
        if article and (self.pending or line.starts_paragraph or not self.para or _closed(self.para[-1].text)):
            self._article(line, article)
            return

        level = line.font_level or heading_level(text)
        if level is not None:
            self._heading_from_pending()
            self._flush_para()
            self.blocks.append(Heading(level, text, page=line.page))
            return

        if self.pending:
            if _ANNOTATION.match(text) or (not line.starts_paragraph and not _CLAUSE_END.search(self.pending[-1].text)
                                           and len(self.pending) < TITLE_MAX_LINES):
                self.pending.append(line)             # iki satırlık kenar başlığı ya da not
                if _CLAUSE_END.search(text) and not _ANNOTATION.match(text):
                    self._close_pending_as_body()     # noktalama ile bitti: başlık değil gövdeymiş
                return
            if self._only_annotations():
                if self._title_candidate(line, text):
                    self.pending.append(line)
                    return
            else:
                self._heading_from_pending()          # maddesiz kısa blok: ara başlık

        if self._title_candidate(line, text):
            self.pending.append(line)
            return
        if self.para and (line.starts_paragraph or _MARKER.match(text)):
            self._flush_para()
        self.para.append(line)

    def _article(self, line: Line, m: re.Match[str]) -> None:
        prefix = (m.group(1) or "") + m.group(2)
        number, rest = m.group(3), m.group(4).strip()
        self.pending_refs = [r for p in self.pending for r in p.refs]
        notes = [p for p in self.pending if _ANNOTATION.match(p.text.strip())]
        title = " ".join(p.text.strip() for p in self.pending if p not in notes)
        self.pending = []
        self._flush_para()
        if not title and rest and self._inline_title(rest):
            heading, rest = line.text.strip(), ""     # "Madde 12 Ödeme"
        else:
            heading = f"{prefix} {number} — {title}" if title else f"{prefix} {number}"
        self._append(Heading(2, heading, page=line.page), [*self.pending_refs, *line.refs])
        self.pending_refs = []
        body = [Line(n.text.strip(), n.page) for n in notes]
        if rest:
            body.append(Line(rest, line.page))
        self.para = body

    # --- yardımcılar -----------------------------------------------------------------------------
    def _title_like(self, text: str) -> bool:
        return (len(text) <= TITLE_MAX_CHARS and not _CLAUSE_END.search(text) and not _MARKER.match(text)
                and not text[0].islower())

    def _title_candidate(self, line: Line, text: str) -> bool:
        """Kenar başlığı adayı: önceki paragraf kapanmış, yeni satırda başlıyor, kısa, noktalama ile bitmiyor."""
        if _ANNOTATION.match(text):
            return not self.para or _closed(self.para[-1].text)
        return (self._title_like(text) and line.short and (line.starts_paragraph or not self.para)
                and (not self.para or _closed(self.para[-1].text)))

    @staticmethod
    def _inline_title(rest: str) -> bool:
        return len(rest) <= INLINE_TITLE_MAX and not rest.startswith("(") and not _CLAUSE_END.search(rest)

    def _only_annotations(self) -> bool:
        return all(_ANNOTATION.match(p.text.strip()) for p in self.pending)

    def _heading_from_pending(self) -> None:
        if not self.pending:
            return
        if self._only_annotations():
            self._close_pending_as_body()
            return
        self._flush_para()
        text = " ".join(p.text.strip() for p in self.pending)
        if len(text) <= TITLE_MAX_CHARS:
            self._append(Heading(3, text, page=self.pending[0].page), [r for p in self.pending for r in p.refs])
            self.pending = []
        else:
            self._close_pending_as_body()

    def _close_pending_as_body(self) -> None:
        if self.pending:
            self._flush_para()
            self.para, self.pending = self.pending, []

    def _flush_para(self) -> None:
        if self.para:
            first, last = self.para[0], self.para[-1]
            self._append(Paragraph("\n".join(p.text.strip() for p in self.para), page=first.page,
                                   page_to=last.page if last.page != first.page else None),
                         [r for p in self.para for r in p.refs])
            self.para = []
        self._flush_footnotes()

    def _append(self, block: Block, refs: list[str]) -> None:
        self.blocks.append(block)
        for ref in refs:
            self.ref_blocks.setdefault(ref, block)

    def _footnote(self, line: Line) -> None:
        if line.footnote_start or not self.footnotes:
            self.footnotes.append([])
        self.footnotes[-1].append(line)

    def _flush_footnotes(self, *, only_placed: bool = False) -> None:
        """Dipnot, işaretinin geçtiği bloğun hemen ardına; işaret henüz açık paragraftaysa paragraf bitince."""
        waiting: list[list[Line]] = []
        for note in self.footnotes:
            text = "\n".join(n.text.strip() for n in note if n.text.strip())
            if not text:
                continue
            block = Paragraph(f"Dipnot: {text}", page=note[0].page)
            target = self.ref_blocks.get(note[0].footnote_id or "")
            index = next((i for i, b in enumerate(self.blocks) if b is target), None)
            if index is not None:
                while index + 1 < len(self.blocks) and _is_footnote(self.blocks[index + 1]):
                    index += 1
                self.blocks.insert(index + 1, block)
            elif only_placed:
                waiting.append(note)
            else:
                self.blocks.append(block)
        self.footnotes = waiting


def _is_footnote(block: Block) -> bool:
    return isinstance(block, Paragraph) and block.text.startswith("Dipnot: ")


def _closed(text: str) -> bool:
    """Paragrafın son satırı cümleyi bitiriyor mu (kenar başlığı ancak bundan sonra gelebilir)."""
    return bool(_SENTENCE_END.search(text.strip()))
