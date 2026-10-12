"""ServiceProbe: iç sağlık uçları + Arq kuyruk uzunluğu. Ayrıntı (hata metni, adres) dönmez."""
from __future__ import annotations

import asyncio
import logging

import httpx
from arq.connections import ArqRedis

from hisar_core.documents.jobs import QUEUE_KEY

log = logging.getLogger("hisar.status")


class HttpServiceProbe:
    def __init__(self, http: httpx.AsyncClient, targets: dict[str, str], arq: ArqRedis) -> None:
        self._http, self._targets, self._arq = http, targets, arq

    async def _ok(self, url: str) -> bool:
        try:
            r = await self._http.get(url, timeout=3.0)
            return r.status_code < 400
        except httpx.HTTPError:
            return False

    async def _queue(self) -> tuple[bool, int | None]:
        try:
            return True, int(await self._arq.zcard(QUEUE_KEY))
        except Exception:                              # Redis yoksa durum "çalışmıyor"
            log.warning("status.queue_probe_failed", exc_info=True)
            return False, None

    async def check(self) -> dict[str, tuple[bool, int | None]]:
        names = list(self._targets)
        results = await asyncio.gather(*(self._ok(self._targets[n]) for n in names), self._queue())
        out: dict[str, tuple[bool, int | None]] = {n: (ok, None) for n, ok in zip(names, results[:-1], strict=True)}
        out["ingest"] = results[-1]
        return out
