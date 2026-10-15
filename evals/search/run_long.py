"""Uzun doküman değerlendirmesi (docs/06 › Kalite ölçümü): uzun, karmaşık bir PDF'te parçalama ve arama.

İki bölüm:
1. Parça kalitesi (ağ ve veritabanı gerekmez): kanıtı bölünen soru, başlıksız parça, sayfa numarası /
   dipnot karışan parça, cümle ortasından başlayan parça, boyut dağılımı.
2. Arama: Recall@8 ve MRR. Doğru parça başlıkla değil KANIT ile tanımlanır (parça içeriği kanıt
   cümlesini içeriyorsa isabet) — ölçüm parçalayıcıdan ve başlık tanımadan bağımsızdır.

    cd infra && make eval-long                       # ikisi (make up + SYSTEM_INGEST_KEY gerekir)
    cd backend && uv run python ../evals/search/run_long.py --yalniz-parcalama
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import harness  # noqa: E402
from modules.knowledge.domain.chunking import Chunk, chunk, estimate_tokens  # noqa: E402
from modules.knowledge.domain.documents.parsers import parse  # noqa: E402
from modules.knowledge.domain.documents.types import detect  # noqa: E402

LONG = HERE / "long"
TOP_K = 8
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


def chunks_of(path: Path) -> list[Chunk]:
    with path.open("rb") as fh:
        doc_type = detect(path.name, fh)
    assert doc_type is not None
    return chunk(parse(doc_type, path.read_bytes()).blocks)


def quality(chunks: list[Chunk], questions: list[dict]) -> dict:
    contents = [norm(c.content) for c in chunks]
    split = [q for q in questions if not any(norm(q["evidence"]) in c for c in contents)]
    sizes = [estimate_tokens(c.content) for c in chunks]

    def page_noise(c: Chunk) -> bool:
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

    from apps.rag_service.config import RagSettings
    from hisar_core.db import make_engine
    from ingest_worker.config import IngestSettings
    from modules.knowledge.adapters.pg_vector_index import PgVectorIndexScope
    from modules.knowledge.adapters.query_embedder import LiteLLMQueryEmbedder
    from modules.knowledge.adapters.rerankers import NoReranker
    from modules.knowledge.domain.search import RankList, SearchQuery
    from modules.knowledge.services.search_service import SearchService

    class NoLimit:
        async def get(self, tenant_id, limit):
            return TOP_K

    settings, key = RagSettings(), IngestSettings().system_ingest_key   # derlemi sistem anahtarı gömer
    if not key:
        print("SYSTEM_INGEST_KEY tanımlı değil: cd infra && make ingest-key", file=sys.stderr)
        return 2
    configs = {
        "yalnız vektör": (RankList.VECTOR,),
        "vektör + turkish + F5 (varsayılan)": (RankList.VECTOR, RankList.TURKISH, RankList.SIMPLE),
    }
    passwords = harness.new_passwords()
    with harness.container(passwords) as pg:
        harness.migrate(pg, passwords)
        async with httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=300) as http:
            tenant, collection, total = await harness.ingest(harness.url(pg, "owner", passwords), http,
                                                             key,
                                                             settings.embedding_dimensions, files=[path])
            engine = make_engine(harness.url(pg, "app", passwords))
            service = SearchService(PgVectorIndexScope(async_sessionmaker(engine, expire_on_commit=False)),
                                    LiteLLMQueryEmbedder(harness.embeddings(http, key,
                                                                            settings.embedding_dimensions)),
                                    NoReranker(), NoLimit(), settings.candidates_per_list, settings.fts_weight)
            print(f"\n{path.name}: {total} parça, {len(questions)} soru\n")
            print(f"| Listeler | Recall@{TOP_K} | Recall@3 | MRR |\n|---|---|---|---|")
            misses: list[str] = []
            for name, lists in configs.items():
                at8 = at3 = 0
                rr = 0.0
                for item in questions:
                    evidence = norm(item["evidence"])
                    hits = await service.search(SearchQuery(tenant, (collection,), item["q"], (), TOP_K, lists))
                    rank = next((n for n, h in enumerate(hits, 1) if evidence in norm(h.content)), None)
                    if rank:
                        at8, at3, rr = at8 + 1, at3 + (rank <= 3), rr + 1 / rank
                    elif name.endswith("(varsayılan)"):
                        top = " › ".join(hits[0].heading_path) if hits else "—"
                        misses.append(f"- {item['q']!r}: ilk sıradaki {top!r}")
                n = len(questions)
                print(f"| {name} | {at8 / n:.2f} | {at3 / n:.2f} | {rr / n:.2f} |")
            await engine.dispose()
    if misses:
        print(f"\nVarsayılanda ilk {TOP_K}'de bulunamayanlar:\n" + "\n".join(misses))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--yalniz-parcalama", action="store_true", help="yalnızca parça kalitesi (ağ yok)")
    parser.add_argument("--goster", type=int, default=0, help="ilk N parçayı yazdır (inceleme için)")
    parser.add_argument("--max-token", type=int, default=None, help="deney: parça üst sınırı (varsayılan üretimdeki)")
    args = parser.parse_args()
    if args.max_token:
        import modules.knowledge.domain.chunking as chunking
        chunking.MAX_TOKENS = args.max_token
        chunking.OVERLAP_TOKENS = max(40, args.max_token // 8)
        print(f"Deney: MAX_TOKENS={chunking.MAX_TOKENS}, OVERLAP_TOKENS={chunking.OVERLAP_TOKENS}\n")
    path, questions = load()
    chunks = chunks_of(path)
    print_quality(quality(chunks, questions))
    for c in chunks[: args.goster]:
        print(f"\n--- {' › '.join(c.heading_path) or '(başlıksız)'} · s.{c.page_from}-{c.page_to} · "
              f"{estimate_tokens(c.content)} token\n{c.content}")
    if args.yalniz_parcalama:
        return 0
    return asyncio.run(search_eval(path, questions))


if __name__ == "__main__":
    raise SystemExit(main())
