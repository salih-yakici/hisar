"""`QueryMasker`'ın guard-service uygulaması (WA, ADR-107 Karar 4): `POST /internal/mask`, çağıranın servis belirteciyle
(agent-service ve runs-worker ayrı belirteç). Kurum gövdede; çağıran koşunun kanıtından verir.

Fail-closed: 200 ve metin alanlı yanıt dışındaki her şey (401, 422, 500, ağ hatası, bozuk yanıt) `MaskingError`'dır,
arama yapılmaz. Adaptörün hata kuralları Brave adaptörüyle aynı: `raise_for_status` yok, `httpx.HTTPError` sabit kodla
`from None`, istisna metni ve gövde kullanılmaz, loglanmaz.
"""
from __future__ import annotations

from http import HTTPStatus
from uuid import UUID

import httpx

from hisar_core.json_values import is_object
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.harness.domain.web_search import MaskingError

MASK_PATH = "/internal/mask"


class HttpQueryMasker:
    def __init__(self, client: httpx.AsyncClient, base_url: str, service_token: str, *, timeout_s: float) -> None:
        self._client, self._url, self._token = client, base_url.rstrip("/") + MASK_PATH, service_token
        self._timeout = timeout_s

    async def mask(self, tenant_id: UUID, text: str) -> str:
        response, failure = await self._post(tenant_id, text)
        if response is None:
            raise MaskingError(failure) from None
        if response.status_code != HTTPStatus.OK:
            raise MaskingError(f"http_{response.status_code}") from None
        try:
            data = response.json()
        except ValueError:
            data = None
        masked = data.get("text") if is_object(data) else None
        if not isinstance(masked, str) or not masked.strip():
            raise MaskingError("bad_response") from None
        return masked

    async def _post(self, tenant_id: UUID, text: str) -> tuple[httpx.Response | None, str]:
        """(yanıt, "") ya da (None, neden kodu); httpx istisnası (istek gövdesi) dışarı taşınmaz."""
        try:
            return await self._client.post(self._url, json={"tenant_id": str(tenant_id), "text": text},
                                           headers={SERVICE_TOKEN_HEADER: self._token}, timeout=self._timeout), ""
        except httpx.TimeoutException:
            return None, "timeout"
        except httpx.HTTPError:
            return None, "network"
