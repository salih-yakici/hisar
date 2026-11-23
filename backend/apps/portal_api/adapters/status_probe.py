"""ServiceProbe: iç sağlık uçları + indeksleme kuyruğunda bekleyen iş sayısı (DBOS, H17). Ayrıntı (hata metni,
adres) dönmez."""
from __future__ import annotations

import asyncio
import logging
from http import HTTPStatus

import httpx
from dbos import DBOSClient

from modules.knowledge.contract import INGEST_QUEUE

log = logging.getLogger("hisar.status")
_SCAN = 10_000          # bekleyen iş sayısı bu değerde kesilir


class HttpServiceProbe:
    def __init__(self, http: httpx.AsyncClient, targets: dict[str, str], jobs: DBOSClient) -> None:
        self._http, self._targets, self._jobs = http, targets, jobs

    async def _ok(self, url: str) -> bool:
        try:
            r = await self._http.get(url, timeout=3.0)
            return r.status_code < HTTPStatus.BAD_REQUEST
        except httpx.HTTPError:
            return False

    async def _queue(self) -> tuple[bool, int | None]:
        try:
            queued = await self._jobs.list_queued_workflows_async(
                queue_name=INGEST_QUEUE, status="ENQUEUED", limit=_SCAN, load_input=False, load_output=False)
            return True, len(queued)
        except Exception:                              # kuyruk okunamıyorsa durum "çalışmıyor"
            log.warning("status.queue_probe_failed", exc_info=True)
            return False, None

    async def check(self) -> dict[str, tuple[bool, int | None]]:
        names = list(self._targets)
        results = await asyncio.gather(*(self._ok(self._targets[n]) for n in names), self._queue())
        out: dict[str, tuple[bool, int | None]] = {n: (ok, None) for n, ok in zip(names, results[:-1], strict=True)}
        out["ingest"] = results[-1]
        return out
