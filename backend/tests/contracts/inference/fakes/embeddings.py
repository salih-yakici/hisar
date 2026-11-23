"""inference sözleşme sahtesi: `FakeEmbeddings` (paket: `tests/contracts/inference/fakes/__init__.py`)."""
from __future__ import annotations

from modules.inference.contract import EmbeddingUnavailableError


class FakeEmbeddings:
    """`EmbeddingGateway`: metnin uzunluğundan sabit vektör; `down` ise EmbeddingUnavailableError."""

    def __init__(self, dimensions: int = 4, down: bool = False) -> None:
        self.dims, self.down, self.calls = dimensions, down, []

    async def embed(self, texts: list[str], metadata: dict[str, str]) -> list[list[float]]:
        self.calls.append((list(texts), dict(metadata)))
        if self.down:
            raise EmbeddingUnavailableError("kapalı")
        return [[float(len(t))] + [0.0] * (self.dims - 1) for t in texts]
