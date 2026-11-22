"""WebhookSender'ın httpx uygulaması (ADR-048): yalnızca çıkış vekilinden (webhook-egress); iç / özel adresleri
vekil ağ düzeyinde reddeder (DNS hilesi dahil). Yönlendirme izlenmez; yanıt gövdesi okunmaz, loglanmaz."""
from __future__ import annotations

import httpx


class HttpWebhookSender:
    def __init__(self, proxy: str | None, timeout_s: float = 10.0) -> None:
        self._client = httpx.AsyncClient(proxy=proxy, timeout=timeout_s, follow_redirects=False, trust_env=False)

    async def post(self, url: str, body: bytes, headers: dict[str, str]) -> tuple[bool, str | None]:
        try:
            r = await self._client.post(url, content=body, headers=headers)
        except httpx.HTTPError as exc:
            return False, type(exc).__name__
        if 200 <= r.status_code < 300:  # noqa: PLR2004 DZ2 taban (ADR-094)
            return True, None
        return False, f"HTTP {r.status_code}"

    async def aclose(self) -> None:
        await self._client.aclose()
