"""`TextMasker`'ın guard-service uygulaması (KAY, ADR-112): `POST /internal/mask-batch`, çağıranın servis belirteciyle.
İstek başına en çok 20 metin, istekler sırayla (K5). Kesimi ve maskeyi guard yapar.

Fail-closed: 200 ve istenen sayıda geçerli öğe dışındaki her yanıt `MaskingError`'dır. Hata kuralları `HttpQueryMasker`
ile aynı: sabit kod, `from None`; istisna metni ve gövde kullanılmaz, loglanmaz."""
from __future__ import annotations

import asyncio
from collections.abc import Sequence
from http import HTTPStatus
from typing import Any
from uuid import UUID

import httpx

from hisar_core.json_values import as_array, is_object
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.guard.contract import ExcerptState
from modules.harness.domain.run_detail import MaskedText
from modules.harness.domain.web_search import MaskingError

MASK_BATCH_PATH = "/internal/mask-batch"
BATCH_TEXTS = 20                     # uç nokta sınırı
REQUEST_S = 5.0                      # isteğin bütünü (K5)


class HttpTextMasker:
    def __init__(self, client: httpx.AsyncClient, base_url: str, service_token: str) -> None:
        self._client, self._url, self._token = client, base_url.rstrip("/") + MASK_BATCH_PATH, service_token

    async def mask(self, tenant_id: UUID, texts: Sequence[str], limit: int) -> list[MaskedText]:
        out = list[MaskedText]()
        for at in range(0, len(texts), BATCH_TEXTS):
            batch = list(texts[at:at + BATCH_TEXTS])
            response, failure = await self._post({"tenant_id": str(tenant_id), "limit": limit, "texts": batch})
            if response is None:
                raise MaskingError(failure) from None
            if response.status_code != HTTPStatus.OK:
                raise MaskingError(f"http_{response.status_code}") from None
            items = _items(response)
            if len(items) != len(batch):
                raise MaskingError("bad_response") from None
            out += items
        return out

    async def _post(self, body: dict[str, Any]) -> tuple[httpx.Response | None, str]:
        """(yanıt, "") ya da (None, neden kodu); httpx istisnası (istek gövdesi) dışarı taşınmaz."""
        try:
            async with asyncio.timeout(REQUEST_S):
                return await self._client.post(self._url, json=body, headers={SERVICE_TOKEN_HEADER: self._token},
                                               timeout=REQUEST_S), ""
        except (TimeoutError, httpx.TimeoutException):
            return None, "timeout"
        except httpx.HTTPError:
            return None, "network"


def _items(response: httpx.Response) -> list[MaskedText]:
    """Yanıtın öğeleri; bozuk yanıtta boş."""
    try:
        data = response.json()
        return [MaskedText(i["text"], ExcerptState(i["state"])) for i in as_array(data["items"])
                if is_object(i) and isinstance(i["text"], str)]
    except (KeyError, TypeError, ValueError):
        return []
