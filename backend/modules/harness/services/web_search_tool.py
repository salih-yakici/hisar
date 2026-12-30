"""`web_search` aracının yürütmesi (WA, ADR-107): maskele → kurum kilidiyle sayaçtan ayır → ara.

- Maskeleme yapılamazsa arama ve ayırma yapılmaz (fail-closed).
- Ayırma sağlayıcıdan önce: sağlayıcı hata verse ya da zaman aşımına uğrasa da arama sayılmış kalır (docs/07).
- Aylık sınır kurum toplamına bakar (operatörün `web_searches_per_month`, 0 = sınırsız); ay kurumun saat diliminde.
- Dört dayanaksız durum (sıfır sonuç, sınır, sağlayıcı hatası, maskeleme yok) modele Türkçe döner; sıfır sonuç boş
  adımdır, ötekiler araç hatasıdır (`WebSearchFailedError` → Toolbox `ToolError`). Sonuç önbelleğe alınmaz.
Sorgu ve sonuç loglanmaz; logda yalnızca sabit neden kodu (§7.7).
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from hisar_core.limits import Limit
from modules.harness.domain.web_search import (
    LIMIT_REACHED,
    NO_RESULTS,
    UNAVAILABLE,
    MaskingError,
    WebSearchError,
    month_of,
    render,
    search_args,
)
from modules.harness.ports import QueryMasker, TenantLimits, WebSearch, WebSearchUsage
from modules.harness.services.call_trail import note_pages

log = logging.getLogger("hisar.agent")
PROVIDER_MARGIN_S = 2           # maskeleme + sağlayıcı bütçesi aracın süre sınırından önce biter (Türkçe dönüş)


@dataclass(frozen=True)
class WebSearchPorts:
    """Kurulumun web araması bağımlılıkları: üçü birlikte verilir (bayrak, anahtar, vekil ve maskeleyici yoksa hiç)."""
    search: WebSearch
    masker: QueryMasker
    usage: WebSearchUsage


class WebSearchFailedError(Exception):
    """Modele araç hatası olarak döner (dayanaksız); `message` sabit Türkçe metin."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class WebSearchTool:
    def __init__(self, ports: WebSearchPorts, limits: TenantLimits, local_now: Callable[[UUID], Awaitable[datetime]],
                 tenant_id: UUID, assistant_slug: str, timeout_s: int,
                 clock: Callable[[], float] = time.monotonic) -> None:
        """`timeout_s`: aracın süre sınırı (`tool_call_timeout_s`). Maskeleme ve sağlayıcı aynı bütçeden harcar; bütçe
        sınırdan `PROVIDER_MARGIN_S` önce biter: model genel zaman aşımını değil Türkçe dönüşü görür."""
        self._ports, self._limits, self._local_now = ports, limits, local_now
        self._tenant, self._slug = tenant_id, assistant_slug
        self._budget, self._clock = max(1, timeout_s - PROVIDER_MARGIN_S), clock

    async def run(self, args: dict[str, Any]) -> str:
        query, count = search_args(args)
        if not query:
            raise WebSearchFailedError("query boş olamaz")
        deadline = self._clock() + self._budget
        try:
            masked = (await asyncio.wait_for(self._ports.masker.mask(self._tenant, query),
                                             timeout=deadline - self._clock())).strip()
        except (MaskingError, TimeoutError) as exc:
            reason = exc.reason if isinstance(exc, MaskingError) else "timeout"
            log.warning("agent.web_search_failed", extra={"stage": "mask", "reason": reason, "status": None})
            raise WebSearchFailedError(UNAVAILABLE) from None
        limit = await self._limits.get(self._tenant, Limit.WEB_SEARCHES_PER_MONTH)
        month = month_of(await self._local_now(self._tenant))
        if not await self._ports.usage.reserve(self._tenant, self._slug, month, limit):
            log.info("agent.web_search_limit", extra={"limit": limit})
            raise WebSearchFailedError(LIMIT_REACHED)
        try:
            remaining = deadline - self._clock()
            if remaining <= 0:
                raise WebSearchError("timeout")
            results = await self._ports.search.search(masked, count, remaining)
        except WebSearchError as exc:
            log.warning("agent.web_search_failed", extra={"stage": "search", "reason": exc.reason,
                                                          "status": exc.status})
            raise WebSearchFailedError(UNAVAILABLE) from None
        note_pages(r.url for r in results)
        return render(results) if results else NO_RESULTS
