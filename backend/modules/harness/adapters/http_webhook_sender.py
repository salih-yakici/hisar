"""WebhookSender'ın httpx uygulaması (ADR-048): yalnızca çıkış vekilinden (webhook-egress); iç / özel adresleri
vekil ağ düzeyinde reddeder (DNS hilesi dahil). Yönlendirme izlenmez; yanıt gövdesi okunmaz, loglanmaz."""
from __future__ import annotations

from http import HTTPStatus

import httpx


class HttpWebhookSender:
    def __init__(self, proxy: str | None, timeout_s: float = 10.0) -> None:
        self._client = httpx.AsyncClient(proxy=proxy, timeout=timeout_s, follow_redirects=False, trust_env=False)

    async def post(self, url: str, body: bytes, headers: dict[str, str]) -> tuple[bool, str | None]:
        try:
            r = await self._client.post(url, content=body, headers=headers)
        except httpx.HTTPError as exc:
            return False, type(exc).__name__
        if HTTPStatus.OK <= r.status_code < HTTPStatus.MULTIPLE_CHOICES:
            return True, None
        return False, f"HTTP {r.status_code}"

    async def aclose(self) -> None:
        await self._client.aclose()
