from collections.abc import AsyncIterator
from dataclasses import dataclass


@dataclass(frozen=True)
class Completion:
    """Tek parça OpenAI uyumlu yanıt gövdesi."""

    body: dict


@dataclass(frozen=True)
class Stream:
    """Aynen aktarılacak SSE akışı."""

    chunks: AsyncIterator[bytes]


ChatOutcome = Completion | Stream
