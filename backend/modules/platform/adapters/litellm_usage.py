"""UsageSource'un LiteLLM uygulaması: ücretsiz günlük kullanım uçları (ADR-018). Master key yalnızca
burada; yanıt ham aktarılmaz — iç model adı (`models` kırılımı) okunmaz, yalnızca takma adlar
(`model_groups`) ve kurumun kendi anahtarları."""
from __future__ import annotations

from datetime import date
from http import HTTPStatus

import httpx

from hisar_core.errors import AppError, Shared
from modules.platform.adapters.litellm_admin import LITELLM_PAGE
from modules.platform.contract import DayUsage, Metrics


def _metrics(m: dict) -> Metrics:
    return Metrics(requests=int(m.get("api_requests") or 0), failed=int(m.get("failed_requests") or 0),
                   prompt_tokens=int(m.get("prompt_tokens") or 0),
                   completion_tokens=int(m.get("completion_tokens") or 0),
                   spend=float(m.get("spend") or 0.0))


USAGE_TIMEOUT_S = 20.0        # geçidin harcama raporu sayfası


class LiteLLMUsage:
    def __init__(self, http: httpx.AsyncClient, base_url: str, master_key: str) -> None:
        self._http, self._url, self._key = http, base_url.rstrip("/"), master_key

    async def _pages(self, path: str, params: dict) -> list[dict]:
        out, page = [], 1
        while True:
            try:
                r = await self._http.get(f"{self._url}{path}",
                                         params={**params, "page": page, "page_size": LITELLM_PAGE},
                                         headers={"Authorization": f"Bearer {self._key}"},
                                         timeout=USAGE_TIMEOUT_S)
            except httpx.HTTPError as exc:
                raise AppError.shared(Shared.GATEWAY_UNAVAILABLE,
                                      f"Kullanım verisi alınamadı: {type(exc).__name__}") from None
            if r.status_code >= HTTPStatus.BAD_REQUEST:
                raise AppError.shared(Shared.GATEWAY_UNAVAILABLE, f"Kullanım verisi HTTP {r.status_code}")
            body = r.json()
            out += body.get("results", [])
            meta = body.get("metadata") or {}
            if not meta.get("has_more") or page >= int(meta.get("total_pages") or 1):
                return out
            page += 1

    async def team_days(self, team_id: str, start: date, end: date) -> list[DayUsage]:
        rows = await self._pages("/team/daily/activity", {"team_ids": team_id, "start_date": start.isoformat(),
                                                          "end_date": end.isoformat()})
        days = []
        for r in rows:
            b = r.get("breakdown") or {}
            # Takım süzgecine ek savunma: yalnızca bu takımın anahtarları
            keys = {h: ((v.get("metadata") or {}).get("key_alias") or "", _metrics(v.get("metrics") or {}))
                    for h, v in (b.get("api_keys") or {}).items()
                    if (v.get("metadata") or {}).get("team_id") in (team_id, None)}
            models = {name: _metrics(v.get("metrics") or {}) for name, v in (b.get("model_groups") or {}).items()}
            days.append(DayUsage(date.fromisoformat(r["date"]), _metrics(r.get("metrics") or {}), models, keys))
        return days

    async def tag_days(self, tag: str, start: date, end: date) -> list[DayUsage]:
        """Tek etiketin (kurumun asistanı) gün gün kullanımı; başka etiketin satırı alınmaz."""
        rows = await self._pages("/tag/daily/activity", {"tags": tag, "start_date": start.isoformat(),
                                                         "end_date": end.isoformat()})
        days = []
        for r in rows:
            entity = ((r.get("breakdown") or {}).get("entities") or {}).get(tag)
            if entity is not None:
                days.append(DayUsage(date.fromisoformat(r["date"]), _metrics(entity.get("metrics") or {})))
        return days

    async def tag_totals(self, tags: list[str], start: date, end: date) -> dict[str, Metrics]:
        if not tags:
            return {}
        rows = await self._pages("/tag/daily/activity", {"tags": ",".join(tags), "start_date": start.isoformat(),
                                                         "end_date": end.isoformat()})
        acc: dict[str, Metrics] = {}
        allowed = set(tags)
        for r in rows:
            for tag, v in ((r.get("breakdown") or {}).get("entities") or {}).items():
                if tag in allowed:                            # yalnızca istenen (kuruma ait) etiketler
                    acc[tag] = acc.get(tag, Metrics()) + _metrics(v.get("metrics") or {})
        return acc
