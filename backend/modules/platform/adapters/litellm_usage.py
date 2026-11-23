"""UsageSource'un LiteLLM uygulaması: ücretsiz günlük kullanım uçları (ADR-018). Master key yalnızca
burada; yanıt ham aktarılmaz — iç model adı (`models` kırılımı) okunmaz, yalnızca takma adlar
(`model_groups`) ve kurumun kendi anahtarları."""
from __future__ import annotations

from datetime import date
from http import HTTPStatus
from typing import Any

import httpx

from hisar_core.errors import AppError, Shared
from modules.platform.adapters.litellm_admin import LITELLM_PAGE
from modules.platform.contract import DayUsage, Metrics


def _part(d: dict[str, Any], key: str) -> dict[str, Any]:
    """Yanıtın iç nesnesi (LiteLLM JSON); yoksa ya da boşsa boş sözlük."""
    part: dict[str, Any] = d.get(key) or {}
    return part


def _metrics(m: dict[str, Any]) -> Metrics:
    return Metrics(requests=int(m.get("api_requests") or 0), failed=int(m.get("failed_requests") or 0),
                   prompt_tokens=int(m.get("prompt_tokens") or 0),
                   completion_tokens=int(m.get("completion_tokens") or 0),
                   spend=float(m.get("spend") or 0.0))


USAGE_TIMEOUT_S = 20.0        # geçidin harcama raporu sayfası


class LiteLLMUsage:
    def __init__(self, http: httpx.AsyncClient, base_url: str, master_key: str) -> None:
        self._http, self._url, self._key = http, base_url.rstrip("/"), master_key

    async def _pages(self, path: str, params: dict[str, str]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        page = 1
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
            body: dict[str, Any] = r.json()
            out += body.get("results", [])
            meta = _part(body, "metadata")
            if not meta.get("has_more") or page >= int(meta.get("total_pages") or 1):
                return out
            page += 1

    async def team_days(self, team_id: str, start: date, end: date) -> list[DayUsage]:
        rows = await self._pages("/team/daily/activity", {"team_ids": team_id, "start_date": start.isoformat(),
                                                          "end_date": end.isoformat()})
        days: list[DayUsage] = []
        for r in rows:
            b = _part(r, "breakdown")
            # Takım süzgecine ek savunma: yalnızca bu takımın anahtarları
            keys = {h: (_part(v, "metadata").get("key_alias") or "", _metrics(_part(v, "metrics")))
                    for h, v in _part(b, "api_keys").items()
                    if _part(v, "metadata").get("team_id") in (team_id, None)}
            models = {name: _metrics(_part(v, "metrics")) for name, v in _part(b, "model_groups").items()}
            days.append(DayUsage(date.fromisoformat(r["date"]), _metrics(_part(r, "metrics")), models, keys))
        return days

    async def tag_days(self, tag: str, start: date, end: date) -> list[DayUsage]:
        """Tek etiketin (kurumun asistanı) gün gün kullanımı; başka etiketin satırı alınmaz."""
        rows = await self._pages("/tag/daily/activity", {"tags": tag, "start_date": start.isoformat(),
                                                         "end_date": end.isoformat()})
        days: list[DayUsage] = []
        for r in rows:
            entity: dict[str, Any] | None = _part(_part(r, "breakdown"), "entities").get(tag)
            if entity is not None:
                days.append(DayUsage(date.fromisoformat(r["date"]), _metrics(_part(entity, "metrics"))))
        return days

    async def tag_totals(self, tags: list[str], start: date, end: date) -> dict[str, Metrics]:
        if not tags:
            return {}
        rows = await self._pages("/tag/daily/activity", {"tags": ",".join(tags), "start_date": start.isoformat(),
                                                         "end_date": end.isoformat()})
        acc: dict[str, Metrics] = {}
        allowed = set(tags)
        for r in rows:
            for tag, v in _part(_part(r, "breakdown"), "entities").items():
                if tag in allowed:                            # yalnızca istenen (kuruma ait) etiketler
                    acc[tag] = acc.get(tag, Metrics()) + _metrics(_part(v, "metrics"))
        return acc
