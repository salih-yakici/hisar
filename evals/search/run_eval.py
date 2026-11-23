"""Arama değerlendirmesi: Recall@8 ve MRR, liste birleşimlerine göre (docs/06 › Kalite ölçümü).

Canlı veritabanına dokunmaz: geçici Postgres konteyneri (üretimle aynı init + göçler), gerçek
ayrıştırıcı/parçalayıcı ve gerçek gömme modeli (LiteLLM `embedding`, sistem anahtarı).
Önkoşul: `make up` (LiteLLM + Ollama bge-m3) ve infra/.env içinde SYSTEM_INGEST_KEY.
Yeniden sıralama (RR): `RERANK_URL` verilirse varsayılan listeler bir de yeniden sıralayıcıyla ölçülür, gecikmeyle.

    cd infra && make eval-search
    cd infra && make gpu-tunnel host=… ; RERANK_URL=http://127.0.0.1:8004 make eval-search
"""
from __future__ import annotations

import asyncio
import json
import os
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import httpx  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker  # noqa: E402

import harness  # noqa: E402
from apps.ingest_worker.config import IngestSettings  # noqa: E402
from apps.rag_service.config import RagSettings  # noqa: E402
from apps.rag_service.dependencies import eval_search  # noqa: E402
from hisar_core.db import make_engine  # noqa: E402

TOP_K = 8
CONFIGS = {
    "yalnız vektör": ("vector",),
    "yalnız turkish FTS": ("turkish",),
    "yalnız simple F5": ("simple",),
    "vektör + turkish": ("vector", "turkish"),
    "vektör + turkish + F5 (varsayılan)": ("vector", "turkish", "simple"),
}
DEFAULT = "vektör + turkish + F5 (varsayılan)"
DEFAULT_RR = "varsayılan + yeniden sıralama"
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
                                                      key, harness.embedding_dimensions())
            docs = len(list((HERE / "corpus").glob("*.md")))
            print(f"Derlem: {docs} doküman, {total} parça; {len(questions)} soru\n")
            engine = make_engine(harness.url(pg, "app", passwords))              # arama uygulama rolüyle (ADR-010)
            sessions = async_sessionmaker(engine, expire_on_commit=False)
            search = eval_search(sessions, http, key, settings)
            rerank_url = os.environ.get("RERANK_URL")
            rhttp = httpx.AsyncClient(base_url=rerank_url or "http://yok", timeout=60)
            configs = {n: (lists, search) for n, lists in CONFIGS.items()}
            if rerank_url:
                for rr_name, reranker in harness.tunnel_rerankers(rhttp).items():
                    configs[rr_name] = (CONFIGS[DEFAULT], eval_search(sessions, http, key, settings, reranker))
            print(f"| Listeler | Recall@{TOP_K} | MRR | gecikme ort / p95 (ms) |\n|---|---|---|---|")
            misses: list[str] = []
            for name, (lists, run) in configs.items():
                found, rr, took = 0, 0.0, []
                for item in questions:
                    started = time.perf_counter()
                    hits = await run(tenant, (collection,), item["q"], lists, TOP_K)
                    took.append((time.perf_counter() - started) * 1000)
                    rank = next((n for n, h in enumerate(hits, 1)
                                 if h.filename == item["file"] and h.heading_path[-1:] == (item["heading"],)), None)
                    if rank:
                        found, rr = found + 1, rr + 1 / rank
                    elif name == (DEFAULT_RR if rerank_url else DEFAULT):
                        top = hits[0].heading_path[-1] if hits else "—"
                        misses.append(f"- {item['q']!r}: beklenen {item['heading']!r}, ilk sıradaki {top!r}")
                p95 = statistics.quantiles(took, n=20)[-1]
                print(f"| {name} | {found / len(questions):.2f} | {rr / len(questions):.2f} | "
                      f"{statistics.mean(took):.0f} / {p95:.0f} |")
            await rhttp.aclose()
            await engine.dispose()
    if misses:
        print(f"\n{DEFAULT_RR if rerank_url else DEFAULT} ilk {TOP_K}'de bulunamayanlar:\n" + "\n".join(misses))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
