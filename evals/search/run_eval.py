"""Arama değerlendirmesi: Recall@8 ve MRR, liste birleşimlerine göre (docs/06 › Kalite ölçümü).

Canlı veritabanına dokunmaz: geçici Postgres konteyneri (üretimle aynı init + göçler), gerçek
ayrıştırıcı/parçalayıcı ve gerçek gömme modeli (LiteLLM `embedding`, sistem anahtarı).
Önkoşul: `make up` (LiteLLM + Ollama bge-m3) ve infra/.env içinde SYSTEM_INGEST_KEY.

    cd infra && make eval-search
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import httpx  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker  # noqa: E402

import harness  # noqa: E402
from apps.rag_service.config import RagSettings  # noqa: E402
from hisar_core.db import make_engine  # noqa: E402
from ingest_worker.config import IngestSettings  # noqa: E402
from modules.knowledge.adapters.pg_vector_index import PgVectorIndexScope  # noqa: E402
from modules.knowledge.adapters.query_embedder import LiteLLMQueryEmbedder  # noqa: E402
from modules.knowledge.adapters.rerankers import NoReranker  # noqa: E402
from modules.knowledge.domain.search import RankList, SearchQuery  # noqa: E402
from modules.knowledge.services.search_service import SearchService  # noqa: E402

TOP_K = 8
CONFIGS = {
    "yalnız vektör": (RankList.VECTOR,),
    "yalnız turkish FTS": (RankList.TURKISH,),
    "yalnız simple F5": (RankList.SIMPLE,),
    "vektör + turkish": (RankList.VECTOR, RankList.TURKISH),
    "vektör + turkish + F5 (varsayılan)": (RankList.VECTOR, RankList.TURKISH, RankList.SIMPLE),
}
class NoLimit:
    async def get(self, tenant_id, limit):
        return TOP_K


async def main() -> int:
    settings, key = RagSettings(), IngestSettings().system_ingest_key   # derlemi sistem anahtarı gömer
    if not key:
        print("SYSTEM_INGEST_KEY tanımlı değil: cd infra && make ingest-key", file=sys.stderr)
        return 2
    questions = json.loads((HERE / "questions.json").read_text())["questions"]
    passwords = harness.new_passwords()
    with harness.container(passwords) as pg:
        harness.migrate(pg, passwords)
        async with httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=120) as http:
            tenant, collection, total = await harness.ingest(harness.url(pg, "owner", passwords), http,
                                                      key, settings.embedding_dimensions)
            docs = len(list((HERE / "corpus").glob("*.md")))
            print(f"Derlem: {docs} doküman, {total} parça; {len(questions)} soru\n")
            engine = make_engine(harness.url(pg, "app", passwords))              # arama uygulama rolüyle (ADR-010)
            service = SearchService(PgVectorIndexScope(async_sessionmaker(engine, expire_on_commit=False)),
                                    LiteLLMQueryEmbedder(harness.embeddings(http, key,
                                                                            settings.embedding_dimensions)),
                                    NoReranker(), NoLimit(), settings.candidates_per_list,
                                    settings.fts_weight)
            print(f"| Listeler | Recall@{TOP_K} | MRR |\n|---|---|---|")
            misses: list[str] = []
            for name, lists in CONFIGS.items():
                found, rr = 0, 0.0
                for item in questions:
                    hits = await service.search(SearchQuery(tenant, (collection,), item["q"], (), TOP_K, lists))
                    rank = next((n for n, h in enumerate(hits, 1)
                                 if h.filename == item["file"] and h.heading_path[-1:] == (item["heading"],)), None)
                    if rank:
                        found, rr = found + 1, rr + 1 / rank
                    elif lists == CONFIGS["vektör + turkish + F5 (varsayılan)"]:
                        top = hits[0].heading_path[-1] if hits else "—"
                        misses.append(f"- {item['q']!r}: beklenen {item['heading']!r}, ilk sıradaki {top!r}")
                print(f"| {name} | {found / len(questions):.2f} | {rr / len(questions):.2f} |")
            await engine.dispose()
    if misses:
        print(f"\nVarsayılanda ilk {TOP_K}'de bulunamayanlar:\n" + "\n".join(misses))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
