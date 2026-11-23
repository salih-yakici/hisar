"""Uzun doküman değerlendirmesi (docs/06 › Kalite ölçümü): uzun, karmaşık bir PDF'te parçalama ve arama.

İki bölüm:
1. Parça kalitesi (ağ ve veritabanı gerekmez): kanıtı bölünen soru, başlıksız parça, sayfa numarası /
   dipnot karışan parça, cümle ortasından başlayan parça, boyut dağılımı.
2. Arama: Recall@8 ve MRR. Doğru parça başlıkla değil KANIT ile tanımlanır (parça içeriği kanıt
   cümlesini içeriyorsa isabet) — ölçüm parçalayıcıdan ve başlık tanımadan bağımsızdır.

    cd infra && make eval-long                       # ikisi (make up + SYSTEM_INGEST_KEY gerekir)
    RERANK_URL=http://127.0.0.1:8004 make eval-long  # + yeniden sıralama (RR; make gpu-tunnel)
    cd backend && uv run python ../evals/search/run_long.py --yalniz-parcalama
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import harness  # noqa: E402
from modules.knowledge.adapters.parsing_document_reader import ParsingDocumentReader  # noqa: E402

READER = ParsingDocumentReader()     # üretimdeki tür tanıma + ayrıştırma + parçalama (knowledge adaptörü)

LONG = HERE / "long"
TOP_K = 8
TOP_3 = 3                    # ilk üç isabet (raporun @3 sütunu)
_LOWER_START = re.compile(r"^(?![a-zçğıöşü]\)\s)[a-zçğıöşü]")     # bent işareti ("b) …") sayılmaz
# "…sözleşme 4 eklerinde…": sayfa numarası metnin ortasında (küçük harf/virgül — sayı — küçük harf)
_PAGE_NUMBER = re.compile(r"[a-zçğıöşü,] (\d{1,3}) (?:=== )?[a-zçğıöşü(]")
# "Madde 6 - (1) Sözleşmenin imzalanmasından…": fıkra metni başlık sanılmış
_BODY_IN_HEADING = re.compile(r"\(\d+\)\s+\S")
_FOOTNOTE = re.compile(r"\b\d \w+ \d+\. Dairesinin|Söz konusu maddenin başlığı")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("’", "'")).strip().casefold()


def load() -> tuple[Path, list[dict]]:
    data = json.loads((LONG / "questions.json").read_text())
    return LONG / data["file"], data["questions"]


def chunks_of(path: Path, max_tokens: int = READER.MAX_TOKENS) -> list:
    """`max_tokens`: deney (--max-token); verilmezse üretimdeki üst sınır."""
    with path.open("rb") as fh:
        doc_type = READER.detect(path.name, fh)
    assert doc_type is not None
    return READER.chunks(doc_type, path.read_bytes(), max_tokens)


def quality(chunks: list, questions: list[dict]) -> dict:
    contents = [norm(c.content) for c in chunks]
    split = [q for q in questions if not any(norm(q["evidence"]) in c for c in contents)]
    sizes = [READER.tokens(c.content) for c in chunks]

    def page_noise(c) -> bool:
        pages = set(range(c.page_from or 0, (c.page_to or c.page_from or 0) + 2))
        return any(int(m.group(1)) in pages for m in _PAGE_NUMBER.finditer(c.content))

    return {
        "parça": len(chunks),
        "token (en az / ortanca / en çok)": f"{min(sizes)} / {int(statistics.median(sizes))} / {max(sizes)}",
        "kanıtı bölünen ya da kaybolan soru": f"{len(split)} / {len(questions)}",
        "başlıksız parça": f"%{100 * sum(not c.heading_path for c in chunks) / len(chunks):.0f}",
        "başlığa gövde metni karışan parça":
            sum(bool(_BODY_IN_HEADING.search(" ".join(c.heading_path))) for c in chunks),
        "sayfa numarası karışan parça": sum(page_noise(c) for c in chunks),
        "etiketsiz dipnot karışan parça": sum(bool(_FOOTNOTE.search(c.content)) and "Dipnot: " not in c.content
                                              for c in chunks),
        "küçük harfle (cümle ortasından) başlayan parça": sum(bool(_LOWER_START.match(c.content)) for c in chunks),
        "_split": split,
    }


def print_quality(q: dict) -> None:
    print("| Parça kalitesi | Değer |\n|---|---|")
    for key, value in q.items():
        if not key.startswith("_"):
            print(f"| {key} | {value} |")
    if q["_split"]:
        print("\nKanıtı tek parçada bulunmayan sorular:")
        for item in q["_split"]:
            print(f"- {item['q']!r} — {item['evidence']!r}")


async def search_eval(path: Path, questions: list[dict]) -> int:
    import httpx
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from apps.ingest_worker.config import IngestSettings
    from apps.rag_service.config import RagSettings
    from apps.rag_service.dependencies import eval_search
    from hisar_core.db import make_engine

    settings, key = RagSettings(), IngestSettings().system_ingest_key   # derlemi sistem anahtarı gömer
    if not key:
        print("SYSTEM_INGEST_KEY tanımlı değil: cd infra && make ingest-key", file=sys.stderr)
        return 2
    configs = {
        "yalnız vektör": ("vector",),
        "vektör + turkish + F5 (varsayılan)": ("vector", "turkish", "simple"),
    }
    passwords = harness.new_passwords()
    with harness.container(passwords) as pg:
        harness.migrate(pg, passwords)
        async with httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=300) as http:
            tenant, collection, total = await harness.ingest(harness.url(pg, "owner", passwords), http,
                                                             key,
                                                             harness.embedding_dimensions(), files=[path])
            engine = make_engine(harness.url(pg, "app", passwords))
            sessions = async_sessionmaker(engine, expire_on_commit=False)
            search = eval_search(sessions, http, key, settings)
            rerank_url = os.environ.get("RERANK_URL")
            rhttp = httpx.AsyncClient(base_url=rerank_url or "http://yok", timeout=60)
            runs = {n: (lists, search) for n, lists in configs.items()}
            target = "vektör + turkish + F5 (varsayılan)"
            if rerank_url:
                target = "varsayılan + yeniden sıralama"
                for rr_name, reranker in harness.tunnel_rerankers(rhttp).items():
                    runs[rr_name] = (configs["vektör + turkish + F5 (varsayılan)"],
                                     eval_search(sessions, http, key, settings, reranker))
            print(f"\n{path.name}: {total} parça, {len(questions)} soru\n")
            print(f"| Listeler | Recall@{TOP_K} | Recall@3 | MRR | gecikme ort / p95 (ms) |\n|---|---|---|---|---|")
            misses: list[str] = []
            for name, (lists, run) in runs.items():
                at8 = at3 = 0
                rr, took = 0.0, []
                for item in questions:
                    evidence = norm(item["evidence"])
                    started = time.perf_counter()
                    hits = await run(tenant, (collection,), item["q"], lists, TOP_K)
                    took.append((time.perf_counter() - started) * 1000)
                    rank = next((n for n, h in enumerate(hits, 1) if evidence in norm(h.content)), None)
                    if rank:
                        at8, at3, rr = at8 + 1, at3 + (rank <= TOP_3), rr + 1 / rank
                    elif name == target:
                        top = " › ".join(hits[0].heading_path) if hits else "—"
                        misses.append(f"- {item['q']!r}: ilk sıradaki {top!r}")
                n = len(questions)
                print(f"| {name} | {at8 / n:.2f} | {at3 / n:.2f} | {rr / n:.2f} | "
                      f"{statistics.mean(took):.0f} / {statistics.quantiles(took, n=20)[-1]:.0f} |")
            await rhttp.aclose()
            await engine.dispose()
    if misses:
        print(f"\n{target}: ilk {TOP_K}'de bulunamayanlar:\n" + "\n".join(misses))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--yalniz-parcalama", action="store_true", help="yalnızca parça kalitesi (ağ yok)")
    parser.add_argument("--goster", type=int, default=0, help="ilk N parçayı yazdır (inceleme için)")
    parser.add_argument("--max-token", type=int, default=None, help="deney: parça üst sınırı (varsayılan üretimdeki)")
    args = parser.parse_args()
    max_tokens = args.max_token or READER.MAX_TOKENS
    if args.max_token:
        print(f"Deney: MAX_TOKENS={max_tokens}, OVERLAP_TOKENS={READER.overlap(max_tokens)}\n")
    path, questions = load()
    chunks = chunks_of(path, max_tokens)
    print_quality(quality(chunks, questions))
    for c in chunks[: args.goster]:
        print(f"\n--- {' › '.join(c.heading_path) or '(başlıksız)'} · s.{c.page_from}-{c.page_to} · "
              f"{READER.tokens(c.content)} token\n{c.content}")
    if args.yalniz_parcalama:
        return 0
    return asyncio.run(search_eval(path, questions))


if __name__ == "__main__":
    raise SystemExit(main())
