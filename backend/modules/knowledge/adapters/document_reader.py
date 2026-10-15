"""`DocumentReader`'ın uygulaması (sözleşme): knowledge'ın ayrıştırıcılarıyla tür tanıma ve düz metin. Ölçüm betikleri
(evals/, H19 bileşen katmanı) parçalamayı da buradan, üretimdeki kodla kullanır."""
from __future__ import annotations

from typing import BinaryIO

from modules.knowledge.contract import DocumentUnreadable
from modules.knowledge.domain import chunking
from modules.knowledge.domain.documents.blocks import ParseError
from modules.knowledge.domain.documents.parsers import parse
from modules.knowledge.domain.documents.plain_text import to_text
from modules.knowledge.domain.documents.types import MIME, DocType, detect


class ParsingDocumentReader:
    def detect(self, filename: str, file: BinaryIO) -> str | None:
        kind = detect(filename, file)
        return kind.value if kind else None

    def plain_text(self, kind: str, data: bytes) -> str:
        try:
            return to_text(parse(DocType(kind), data))
        except ParseError as exc:
            raise DocumentUnreadable(exc.code) from None

    # --- ölçüm (evals/): üretimdeki ayrıştırma + parçalama ---------------------------------------------------
    def mime(self, kind: str) -> str:
        return MIME[DocType(kind)]

    def chunks(self, kind: str, data: bytes, max_tokens: int | None = None) -> list[chunking.Chunk]:
        """Ayrıştır + parçala (alma hattıyla aynı). `max_tokens`: yalnızca deney (`chunking.limits`)."""
        blocks = parse(DocType(kind), data).blocks
        if max_tokens is None:
            return chunking.chunk(blocks)
        with chunking.limits(max_tokens):
            return chunking.chunk(blocks)

    @staticmethod
    def embedding_text(chunk: chunking.Chunk) -> str:
        return chunking.embedding_input(chunk)

    @staticmethod
    def tokens(text: str) -> int:
        return chunking.estimate_tokens(text)
