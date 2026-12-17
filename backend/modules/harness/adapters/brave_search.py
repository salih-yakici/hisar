"""`WebSearch`'ün Brave Search uygulaması (WA, ADR-107 Karar 3): sabit HTTPS adres, sorgu `params=` ile, platform
anahtarı başlıkta. İstemciyi bileşim kurar (`trust_env=False`, çıkış vekili `search-egress`, yönlendirme izlenmez).

Hata yolu sorgu taşımaz: durum kodu burada eşlenir (`raise_for_status` yok), her `httpx.HTTPError` sabit kodlu
`WebSearchError`'a `from None` ile çevrilir ve `except` bloğunun dışında yükseltilir (httpx istisnası istek adresini,
yani sorguyu taşır; zincire de girmez). İstisna metni, istek nesnesi ve yanıt gövdesi kullanılmaz, loglanmaz.
"""
from __future__ import annotations

from http import HTTPStatus

import httpx

from hisar_core.json_values import as_array, is_object
from modules.harness.domain.web_search import SNIPPET_MAX, TITLE_MAX, URL_MAX, WebResult, WebSearchError, clean

BRAVE_URL = "https://api.search.brave.com/res/v1/web/search"
KEY_HEADER = "X-Subscription-Token"
USER_AGENT = "hisar-web-search/1"             # genel: kurum ya da kişi kimliği başlıkta yok


class BraveWebSearch:
    def __init__(self, client: httpx.AsyncClient, api_key: str) -> None:
        self._client, self._key = client, api_key

    async def search(self, query: str, count: int, timeout_s: float) -> list[WebResult]:
        response, failure = await self._get(query, count, timeout_s)
        if response is None:
            raise WebSearchError(failure) from None
        if response.status_code != HTTPStatus.OK:
            raise WebSearchError(_reason(response.status_code), response.status_code) from None
        data = _json(response)
        web = data.get("web") if is_object(data) else None
        if not is_object(web):
            raise WebSearchError("bad_response", response.status_code) from None
        # Adres de tek satır: sonuç metnindeki yeni satır modele giden listeye sahte satır sokamaz
        results = [WebResult(clean(str(x.get("title") or ""), TITLE_MAX), clean(str(x.get("url") or ""), URL_MAX),
                             clean(str(x.get("description") or ""), SNIPPET_MAX))
                   for x in as_array(web.get("results")) if is_object(x)]
        return [r for r in results if r.url.startswith(("https://", "http://"))][:count]

    async def _get(self, query: str, count: int, timeout_s: float) -> tuple[httpx.Response | None, str]:
        """(yanıt, "") ya da (None, neden kodu)."""
        try:
            return await self._client.get(BRAVE_URL, params={"q": query, "count": count}, timeout=timeout_s,
                                          headers={KEY_HEADER: self._key, "Accept": "application/json",
                                                   "User-Agent": USER_AGENT}), ""
        except httpx.TimeoutException:
            return None, "timeout"
        except httpx.ProxyError:
            return None, "proxy"                    # vekil reddi (izinsiz hedef, iç adres)
        except httpx.HTTPError:
            return None, "network"


def _json(response: httpx.Response) -> object:
    try:
        return response.json()
    except ValueError:
        return None


def _reason(status: int) -> str:
    if status == HTTPStatus.TOO_MANY_REQUESTS:
        return "rate_limited"
    if status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
        return "auth"
    return "rejected" if status < HTTPStatus.INTERNAL_SERVER_ERROR else "upstream"
