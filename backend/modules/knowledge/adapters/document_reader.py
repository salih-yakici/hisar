"""`DocumentReader`'ın uygulaması (sözleşme): knowledge'ın ayrıştırıcılarıyla tür tanıma ve düz metin."""
from __future__ import annotations

from typing import BinaryIO

from modules.knowledge.contract import DocumentUnreadable
from modules.knowledge.domain.documents.blocks import ParseError
from modules.knowledge.domain.documents.parsers import parse
from modules.knowledge.domain.documents.plain_text import to_text
from modules.knowledge.domain.documents.types import DocType, detect


class ParsingDocumentReader:
    def detect(self, filename: str, file: BinaryIO) -> str | None:
        kind = detect(filename, file)
        return kind.value if kind else None

    def plain_text(self, kind: str, data: bytes) -> str:
        try:
            return to_text(parse(DocType(kind), data))
        except ParseError as exc:
            raise DocumentUnreadable(exc.code) from None
