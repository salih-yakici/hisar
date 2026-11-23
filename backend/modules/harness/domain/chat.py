from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Completion:
    """Tek parça OpenAI uyumlu yanıt gövdesi."""

    body: dict[str, Any]


@dataclass(frozen=True)
class Stream:
    """Aynen aktarılacak SSE akışı."""

    chunks: AsyncIterator[bytes]


ChatOutcome = Completion | Stream
