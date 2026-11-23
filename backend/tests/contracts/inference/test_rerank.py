"""inference `RerankGateway` (ANAYASA §9 sözleşme testi; DZ3 A1). Aynı testler sahteye (`FakeRerankGateway`) ve
gerçek uygulamaya (`LiteLLMRerank` → canlı LiteLLM, `reranker` rolü ve katalogdaki talimat biçimi; `make test-live`).
Gerçek taraf dış bileşene (model geçidi ve yeniden sıralayıcı) gittiği için canlı; yerel katalogda rol yoksa
atlanır. Yanıt eşlemesinin ayrıntısı sahte geçitle tests/modules/knowledge/test_rerank.py'de.

Kullanıcı tarafı — knowledge (`GatewayReranker`, rag-service araması) şuna dayanır:
- her dokümanın puanı girdiyle aynı sırada, ilgili doküman ilgisizden yüksek;
- doküman yoksa çağrı yapılmaz, boş liste;
- her hata (izin, erişim, beklenmeyen cevap) `RerankUnavailableError`: arama RRF sırasıyla sürer.
"""
from dataclasses import dataclass, field
from uuid import uuid4

import httpx
import pytest

from modules.inference.adapters.litellm_rerank import LiteLLMRerank
from modules.inference.contract import RerankGateway, RerankUnavailableError
from tests.contracts.inference.fakes import FakeRerankGateway
from tests.contracts.inference.live import DEAD, litellm, live_catalog

QUERY = "Yıllık izin kaç gün?"
DOCS = ["Otopark girişinde kart okutulur.", "Yıllık izin süresi 14 iş günüdür; izin kıdemle artar.",
        "Yemekhane 12:00'de açılır."]


@dataclass
class Side:
    gateway: RerankGateway
    broken: list[RerankGateway] = field(default_factory=list)       # izinsiz anahtar, erişilemeyen geçit


@pytest.fixture(params=["sahte", pytest.param("litellm", marks=pytest.mark.live)])
async def side(request):
    if request.param == "sahte":
        yield Side(FakeRerankGateway(), [FakeRerankGateway(down=True)])
        return
    cat = live_catalog("reranker")
    spec = cat.model("reranker").spec
    formats = (spec.get("rerank_query", "{query}"), spec.get("rerank_document", "{document}"))
    async with litellm() as (http, master), httpx.AsyncClient(base_url=DEAD) as dead:
        name = cat.name("reranker")
        yield Side(LiteLLMRerank(http, master, name, 60, *formats),
                   [LiteLLMRerank(http, f"sk-yok-{uuid4().hex}", name, 60, *formats),
                    LiteLLMRerank(dead, master, name, 5, *formats)])


async def test_scores_in_input_order_relevant_first(side):
    scores = await side.gateway.rerank(QUERY, DOCS)
    assert len(scores) == len(DOCS) and all(isinstance(s, float) for s in scores)
    assert scores[1] == max(scores) and scores[1] > scores[0] and scores[1] > scores[2]


async def test_no_documents_no_call(side):
    assert await side.gateway.rerank(QUERY, []) == []
    for broken in side.broken:                       # bozuk geçitte de çağrı yok
        assert await broken.rerank(QUERY, []) == []


async def test_every_failure_is_rerank_unavailable(side):
    for broken in side.broken:
        with pytest.raises(RerankUnavailableError):
            await broken.rerank(QUERY, DOCS)
