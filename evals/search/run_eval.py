"""Arama değerlendirmesi: Recall@8 ve MRR, liste birleşimlerine göre (docs/06 › Kalite ölçümü).

Canlı veritabanına dokunmaz: geçici Postgres konteyneri (üretimle aynı init + göçler), gerçek
ayrıştırıcı/parçalayıcı ve gerçek gömme modeli (LiteLLM `embedding`, sistem anahtarı).
Önkoşul: `make up` (LiteLLM + Ollama bge-m3) ve infra/.env içinde SYSTEM_INGEST_KEY.

    cd infra && make eval-search
"""
from __future__ import annotations

import asyncio
import json
import secrets
import subprocess
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

import httpx  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker  # noqa: E402
from testcontainers.community.postgres import PostgresContainer  # noqa: E402

from hisar_core.db import make_engine, tenant_session  # noqa: E402
from hisar_core.documents.types import DocType  # noqa: E402
from hisar_core.embeddings import embed  # noqa: E402
from ingest_worker.domain.chunking import chunk, embedding_input  # noqa: E402
from ingest_worker.parsers import parse  # noqa: E402
from rag_service.adapters.embedder import LiteLLMQueryEmbedder  # noqa: E402
from rag_service.adapters.pg_index import PgChunkIndex, _vector  # noqa: E402
from rag_service.adapters.rerankers import NoReranker  # noqa: E402
from rag_service.config import RagSettings  # noqa: E402
from rag_service.domain.search import RankList, SearchQuery  # noqa: E402
from rag_service.services.search_service import SearchService  # noqa: E402

TOP_K = 8
CONFIGS = {
    "yalnız vektör": (RankList.VECTOR,),
    "yalnız turkish FTS": (RankList.TURKISH,),
    "yalnız simple F5": (RankList.SIMPLE,),
    "vektör + turkish": (RankList.VECTOR, RankList.TURKISH),
    "vektör + turkish + F5 (varsayılan)": (RankList.VECTOR, RankList.TURKISH, RankList.SIMPLE),
}
ROLES = ("hisar", "owner", "app", "ro", "ops", "monitor")
INIT_DIR = BACKEND.parent / "infra" / "postgres" / "init"


class NoLimit:
    async def get(self, tenant_id, limit):
        return TOP_K


def _container(passwords: dict[str, str]) -> PostgresContainer:
    c = PostgresContainer("pgvector/pgvector:pg16", username="hisar", password=passwords["hisar"], dbname="hisar",
                          driver="asyncpg")
    env = {"HISAR_OWNER_PASSWORD": "owner", "HISAR_APP_PASSWORD": "app", "HISAR_RO_PASSWORD": "ro",
           "HISAR_OPS_PASSWORD": "ops", "MONITOR_DB_PASSWORD": "monitor"}
    for name, role in env.items():
        c = c.with_env(name, passwords[role])
    for name in ("KC_DB_PASSWORD", "LITELLM_DB_PASSWORD", "LANGFUSE_DB_PASSWORD", "OWUI_DB_PASSWORD"):
        c = c.with_env(name, secrets.token_urlsafe(12))
    return c.with_volume_mapping(str(INIT_DIR), "/docker-entrypoint-initdb.d", "ro")


def _url(pg: PostgresContainer, role: str, passwords: dict[str, str]) -> str:
    host, port = pg.get_container_host_ip(), pg.get_exposed_port(5432)
    return f"postgresql+asyncpg://hisar_{role}:{passwords[role]}@{host}:{port}/hisar"


async def _ingest(owner_url: str, http: httpx.AsyncClient, key: str, dims: int) -> tuple[uuid.UUID, uuid.UUID, int]:
    tenant, collection = uuid.uuid4(), uuid.uuid4()
    engine = make_engine(owner_url)
    sessions = async_sessionmaker(engine)
    total = 0
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text("INSERT INTO tenants (id, name, slug) VALUES (:t, 'Değerlendirme', 'eval')"), {"t": tenant})
        await s.execute(text("INSERT INTO collections (id, tenant_id, name) VALUES (:c, :t, 'Derlem')"),
                        {"c": collection, "t": tenant})
        for path in sorted((HERE / "corpus").glob("*.md")):
            doc = uuid.uuid4()
            await s.execute(text("INSERT INTO documents (id, tenant_id, collection_id, filename, mime_type, object_key,"
                                 " status) VALUES (:d, :t, :c, :f, 'text/markdown', :k, 'ready')"),
                            {"d": doc, "t": tenant, "c": collection, "f": path.name, "k": f"eval/{path.name}"})
            chunks = chunk(parse(DocType.MARKDOWN, path.read_bytes()).blocks)
            vectors = await embed(http, key, [embedding_input(c) for c in chunks],
                                  {"tenant_id": str(tenant), "purpose": "eval"}, dims)
            for i, (c, v) in enumerate(zip(chunks, vectors, strict=True)):
                await s.execute(text("""
                    INSERT INTO chunks (tenant_id, collection_id, document_id, document_version, ordinal, content,
                                        heading_path, page_from, page_to, embedding)
                    VALUES (:t, :c, :d, 1, :o, :content, :hp, :pf, :pt, CAST(:e AS vector))"""),
                    {"t": tenant, "c": collection, "d": doc, "o": i, "content": c.content,
                     "hp": list(c.heading_path), "pf": c.page_from, "pt": c.page_to, "e": _vector(v)})
            total += len(chunks)
    await engine.dispose()
    return tenant, collection, total


async def main() -> int:
    settings = RagSettings()
    if not settings.system_ingest_key:
        print("SYSTEM_INGEST_KEY tanımlı değil: cd infra && make ingest-key", file=sys.stderr)
        return 2
    questions = json.loads((HERE / "questions.json").read_text())["questions"]
    passwords = {r: secrets.token_urlsafe(12) for r in ROLES}
    with _container(passwords) as pg:
        subprocess.run(["uv", "run", "alembic", "-x", f"url={_url(pg, 'owner', passwords)}", "upgrade", "head"],
                       cwd=BACKEND, check=True, capture_output=True)
        async with httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=120) as http:
            tenant, collection, total = await _ingest(_url(pg, "owner", passwords), http,
                                                      settings.system_ingest_key, settings.embedding_dimensions)
            print(f"Derlem: {len(list((HERE / 'corpus').glob('*.md')))} doküman, {total} parça; {len(questions)} soru\n")
            engine = make_engine(_url(pg, "app", passwords))              # arama uygulama rolüyle (ADR-010)
            service = SearchService(PgChunkIndex(async_sessionmaker(engine, expire_on_commit=False)),
                                    LiteLLMQueryEmbedder(http, settings.system_ingest_key,
                                                         settings.embedding_dimensions),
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
