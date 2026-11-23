"""Ayrıştırıcıların ortak çıktısı (ADR-017 md. 1): sırayla başlık / paragraf / tablo blokları."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Heading:
    level: int              # 1 = en üst
    text: str
    page: int | None = None


@dataclass(frozen=True)
class Paragraph:
    text: str
    page: int | None = None
    page_to: int | None = None      # sayfa geçişinde birleşen paragrafın son sayfası (aynı sayfadaysa None)


@dataclass(frozen=True)
class Table:
    rows: tuple[tuple[str, ...], ...]     # ilk satır başlık kabul edilir
    page: int | None = None


Block = Heading | Paragraph | Table


@dataclass(frozen=True)
class ParsedDocument:
    blocks: list[Block] = field(default_factory=list[Block])
    page_count: int | None = None


class ParseError(Exception):
    """Doküman hata kodu (docs/03 › Doküman hata kodları) taşır; kullanıcıya Türkçesi gösterilir."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code, self.detail = code, detail
