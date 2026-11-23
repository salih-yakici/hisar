"""LoadGauge: vLLM /metrics'ten bekleyen istek sayısı (docs/11 › GPU rekabeti)."""
from __future__ import annotations

import httpx

from hisar_core.metrics import PROBE_TIMEOUT_S


class VllmQueueGauge:
    def __init__(self, http: httpx.AsyncClient, url: str) -> None:
        self._http, self._url = http, url

    async def queue_depth(self) -> int | None:
        try:
            text = (await self._http.get(self._url, timeout=PROBE_TIMEOUT_S)).text
        except httpx.HTTPError:
            return None                      # ölçülemiyorsa beklemeden devam (sohbet kendi sınırlarıyla korunur)
        total = 0.0
        for line in text.splitlines():
            if line.startswith("vllm:num_requests_waiting"):
                total += float(line.rsplit(" ", 1)[-1])
        return int(total)


class NoGauge:
    """Yerel (Ollama): ölçü yok."""

    async def queue_depth(self) -> int | None:
        return None
