"""LoadGauge yerel (Ollama) uygulaması: ölçü yok (docs/11 › GPU rekabeti)."""
from __future__ import annotations


class NoGauge:
    """Yerel (Ollama): ölçü yok."""

    async def queue_depth(self) -> int | None:
        return None
