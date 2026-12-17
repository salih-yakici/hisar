"""Sahte, deterministik web araması (WA adım 5, ADR-107): Brave çağrılmaz, sorgu dışarı gitmez. Ürünün `web_search`
aracı gerçek akışıyla koşar (maskele → kurum kilidiyle ayır → ara); yalnızca üç bağımlılık sahtedir.

Senaryodaki `web` alanı turun web sonucudur:
  liste           sonuçlar ({title, url, snippet}); boş liste = sıfır sonuç ("Web aramasında sonuç bulunamadı.")
  provider_error  sağlayıcı hatası (`WebSearchError`; "Web araması şu an yapılamıyor.")
  limit           aylık sınır dolu (`reserve` False; "Bu ayın web araması sınırı doldu ...")
  masking_error   sorgu maskelenemedi (`MaskingError`; arama ve ayırma yok, "Web araması şu an yapılamıyor.")

Bu modül yalnızca web'li senaryoda yüklenir (`engine_bench`): taban koşusu (`--web off`) web araması olmayan eski
çekirdekte de koşabilsin; alanın doğrulaması ve yargıç kaynağındaki biçimi bu yüzden saf `retrieval_scoring`'de
(`validate_web`, `web_evidence`). Hata türleri ve sonuç tipi adaptörlerin içe aktardığı adlardır (bileşen katmanı
yalnızca bağlama noktası import eder, `test_architecture`). Kurum bayrağı `engine_bench.WEB_ALLOWED`.
"""
from __future__ import annotations

from apps.agent_service.dependencies import WebSearchPorts
from modules.harness.adapters.brave_search import WebResult, WebSearchError
from modules.harness.adapters.http_query_masker import MaskingError


class FakeWeb:
    """Sorgudan bağımsız, turun sabit sonucu; `turn` her turdan önce yazılır. `attempts`: modelin `web_search`
    çağrısı (maskeleyiciye ulaşan), `calls`: sağlayıcıya ulaşan arama."""

    def __init__(self) -> None:
        self.turn: object = []
        self.attempts = self.calls = 0

    async def search(self, query: str, count: int, timeout_s: float) -> list[WebResult]:
        self.calls += 1
        if self.turn == "provider_error":
            raise WebSearchError("unavailable", 503)
        rows = self.turn if isinstance(self.turn, list) else []
        return [WebResult(r["title"], r["url"], r["snippet"]) for r in rows[:count]]


class FakeMasker:
    def __init__(self, web: FakeWeb) -> None:
        self._web = web

    async def mask(self, tenant_id, text: str) -> str:
        self._web.attempts += 1
        if self._web.turn == "masking_error":
            raise MaskingError("unavailable")
        return text


class FakeUsage:
    def __init__(self, web: FakeWeb) -> None:
        self._web = web

    async def reserve(self, tenant_id, assistant_slug, month, monthly_limit) -> bool:
        return self._web.turn != "limit"


def ports() -> tuple[WebSearchPorts, FakeWeb]:
    """Koşunun portları ve turu yazılacak sahte sağlayıcı."""
    web = FakeWeb()
    return WebSearchPorts(web, FakeMasker(web), FakeUsage(web)), web
