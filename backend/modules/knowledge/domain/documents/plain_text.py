"""Ayrıştırılmış doküman → düz metin (ADR-038: sohbete eklenen dosya). Başlıklar `#` ile, tablolar `|` satırlarıyla;
model yapıyı okuyabilsin, parçalama yok."""
from __future__ import annotations

from modules.knowledge.domain.documents.blocks import Heading, Paragraph, ParsedDocument, Table


def to_text(doc: ParsedDocument) -> str:
    parts: list[str] = []
    for block in doc.blocks:
        if isinstance(block, Heading):
            parts.append(f"{'#' * max(1, min(block.level, 6))} {block.text.strip()}")
        elif isinstance(block, Paragraph):
            parts.append(block.text.strip())
        elif isinstance(block, Table):
            parts.append("\n".join("| " + " | ".join(c.strip() for c in row) + " |" for row in block.rows))
    return "\n\n".join(p for p in parts if p)

