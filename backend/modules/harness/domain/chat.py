from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Completion:
    """Tek parça OpenAI uyumlu yanıt gövdesi. `release`: biten arka plan koşusunun durumunu siler; sonuç kaydedildikten
    sonra çağrılır (CY)."""

    body: dict[str, Any]
    release: Callable[[], Awaitable[None]] | None = None


@dataclass(frozen=True)
class Stream:
    """Aynen aktarılacak SSE akışı."""

    chunks: AsyncIterator[bytes]


ChatOutcome = Completion | Stream
