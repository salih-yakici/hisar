"""`DocumentReader`'ın uygulaması (sözleşme): knowledge'ın ayrıştırıcılarıyla tür tanıma ve düz metin. Ölçüm betikleri
(evals/, H19 bileşen katmanı) parçalamayı da buradan, üretimdeki kodla kullanır."""
from __future__ import annotations

from typing import BinaryIO

from modules.knowledge.adapters.parsers import parse
from modules.knowledge.contract import DocumentUnreadableError
from modules.knowledge.domain import chunking
from modules.knowledge.domain.documents.blocks import ParseError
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
            raise DocumentUnreadableError(exc.code) from None

    # --- ölçüm (evals/): üretimdeki ayrıştırma + parçalama ---------------------------------------------------
    def mime(self, kind: str) -> str:
        return MIME[DocType(kind)]

    MAX_TOKENS = chunking.MAX_TOKENS          # üretimdeki parça üst sınırı (deneyin varsayılanı)

    def chunks(self, kind: str, data: bytes, max_tokens: int = chunking.MAX_TOKENS) -> list[chunking.Chunk]:
        """Ayrıştır + parçala (alma hattıyla aynı). `max_tokens`: yalnızca deney (parça üst sınırı)."""
        return chunking.chunk(parse(DocType(kind), data).blocks, max_tokens=max_tokens)

    @staticmethod
    def overlap(max_tokens: int) -> int:
        """Parçalar arası örtüşme (token), üst sınırdan türer."""
        return chunking.overlap_tokens(max_tokens)

    @staticmethod
    def embedding_text(chunk: chunking.Chunk) -> str:
        return chunking.embedding_input(chunk)

    @staticmethod
    def tokens(text: str) -> int:
        return chunking.estimate_tokens(text)
