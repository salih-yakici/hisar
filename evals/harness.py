"""Değerlendirme betiklerinin ortak altyapısı: geçici Postgres (üretimle aynı init + göçler), derlem
yükleme (gerçek ayrıştırıcı, parçalayıcı, gömme). Canlı veritabanına dokunmaz."""
from __future__ import annotations

import secrets
import subprocess
import sys
import uuid
from pathlib import Path

EVALS = Path(__file__).resolve().parent
BACKEND = EVALS.parent / "backend"
sys.path.insert(0, str(BACKEND))

import httpx  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker  # noqa: E402
from testcontainers.community.postgres import PostgresContainer  # noqa: E402

from hisar_core.db import make_engine, tenant_session  # noqa: E402
from modules.inference.adapters.litellm_embeddings import LiteLLMEmbeddings  # noqa: E402
from modules.knowledge.adapters.document_reader import ParsingDocumentReader  # noqa: E402
from modules.knowledge.adapters.pg_vector_index import _vector  # noqa: E402

READER = ParsingDocumentReader()     # üretimdeki tür tanıma + ayrıştırma + parçalama (knowledge adaptörü)

ROLES = ("hisar", "owner", "app", "ro", "ops", "monitor")


def embedding_model() -> str:
    """Katalogdaki gömme modelinin adı (models.toml, ortamın arka ucu)."""
    from hisar_core.config import CoreSettings
    from modules.inference.adapters.toml_catalog import catalog
    s = CoreSettings()
    return catalog(s.models_file, s.model_backend).name("embedding")
# Qwen3-Reranker model kartının talimat biçimi (deney, RR adım 4): ölçümde ham biçimle karşılaştırılır
_QWEN3_PREFIX = ("<|im_start|>system\nJudge whether the Document meets the requirements based on the Query and the "
                 "Instruct provided. Note that the answer can only be \"yes\" or \"no\".<|im_end|>\n<|im_start|>user\n")
_QWEN3_SUFFIX = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
_QWEN3_TASK = "Given a web search query, retrieve relevant passages that answer the query"


class _Qwen3Format:
    def __init__(self, gateway) -> None:
        self._gateway = gateway

    async def rerank(self, query: str, documents: list[str]) -> list[float]:
        return await self._gateway.rerank(f"{_QWEN3_PREFIX}<Instruct>: {_QWEN3_TASK}\n<Query>: {query}\n",
                                          [f"<Document>: {d}{_QWEN3_SUFFIX}" for d in documents])


def tunnel_rerankers(http: httpx.AsyncClient) -> dict:
    """RR K3: `RERANK_URL` (GPU'daki vLLM, ör. http://172.16.225.20:8004 ya da tünelle 127.0.0.1:8004) üzerinden
    yeniden sıralayıcı, üretimdeki adaptörle: ad → Reranker (ham ve talimat biçimli). vLLM'de kimlik yok (erişim
    güvenlik duvarıyla); prod anahtarı gerekmez. `http` RERANK_URL tabanlı istemci olmalı."""
    from hisar_core.config import CoreSettings
    from modules.inference.adapters.litellm_rerank import LiteLLMRerank
    from modules.inference.adapters.toml_catalog import catalog
    from modules.knowledge.adapters.rerankers import GatewayReranker
    model = catalog(CoreSettings().models_file, "vllm").name("reranker")      # vLLM katalogdaki adla sunar
    gateway = LiteLLMRerank(http, "yok", model, 30.0)
    return {"varsayılan + yeniden sıralama": GatewayReranker(gateway),
            "varsayılan + yeniden sıralama (talimatlı)": GatewayReranker(_Qwen3Format(gateway))}


INIT_DIR = BACKEND.parent / "infra" / "postgres" / "init"
CORPUS = EVALS / "search" / "corpus"


def embeddings(http: httpx.AsyncClient, key: str, dims: int) -> LiteLLMEmbeddings:
    """Gömme (inference): katalogdaki `embedding` rolü."""
    return LiteLLMEmbeddings(http, key, embedding_model(), dims)


def container(passwords: dict[str, str]) -> PostgresContainer:
    c = PostgresContainer("pgvector/pgvector:pg16", username="hisar", password=passwords["hisar"], dbname="hisar",
                          driver="psycopg")
    env = {"HISAR_OWNER_PASSWORD": "owner", "HISAR_APP_PASSWORD": "app", "HISAR_RO_PASSWORD": "ro",
           "HISAR_OPS_PASSWORD": "ops", "MONITOR_DB_PASSWORD": "monitor"}
    for name, role in env.items():
        c = c.with_env(name, passwords[role])
    for name in ("KC_DB_PASSWORD", "LITELLM_DB_PASSWORD", "LANGFUSE_DB_PASSWORD"):
        c = c.with_env(name, secrets.token_urlsafe(12))
    return c.with_volume_mapping(str(INIT_DIR), "/docker-entrypoint-initdb.d", "ro")


def new_passwords() -> dict[str, str]:
    return {r: secrets.token_urlsafe(12) for r in ROLES}


def url(pg: PostgresContainer, role: str, passwords: dict[str, str]) -> str:
    host, port = pg.get_container_host_ip(), pg.get_exposed_port(5432)
    return f"postgresql+psycopg://hisar_{role}:{passwords[role]}@{host}:{port}/hisar"


def migrate(pg: PostgresContainer, passwords: dict[str, str]) -> None:
    subprocess.run(["uv", "run", "alembic", "-x", f"url={url(pg, 'owner', passwords)}", "upgrade", "head"],
                   cwd=BACKEND, check=True, capture_output=True)


async def ingest(owner_url: str, http: httpx.AsyncClient, key: str, dims: int,
                 corpus: Path = CORPUS, files: list[Path] | None = None) -> tuple[uuid.UUID, uuid.UUID, int]:
    """Bir kiracı + tek koleksiyon; derlemdeki her dosya (varsayılan: .md) ready doküman olarak indekslenir.
    Tür, üretimdeki gibi uzantı + içerik imzasından (knowledge `DocumentReader`)."""
    tenant, collection = uuid.uuid4(), uuid.uuid4()
    engine = make_engine(owner_url)
    sessions = async_sessionmaker(engine)
    total = 0
    async with tenant_session(sessions, tenant) as s:
        await s.execute(text("INSERT INTO tenants (id, name, slug) VALUES (:t, 'Değerlendirme', 'eval')"),
                        {"t": tenant})
        await s.execute(text("INSERT INTO collections (id, tenant_id, name) VALUES (:c, :t, 'Derlem')"),
                        {"c": collection, "t": tenant})
        # tek seferlik ölçüm betiği: derlem listesi küçük, olay döngüsünü bekletmesi önemsiz
        for path in files if files is not None else sorted(corpus.glob("*.md")):  # noqa: ASYNC240
            doc = uuid.uuid4()
            with path.open("rb") as fh:
                doc_type = READER.detect(path.name, fh)
            assert doc_type is not None, path
            await s.execute(text("INSERT INTO documents (id, tenant_id, collection_id, filename, mime_type, object_key,"
                                 " status) VALUES (:d, :t, :c, :f, :m, :k, 'ready')"),
                            {"d": doc, "t": tenant, "c": collection, "f": path.name, "m": READER.mime(doc_type),
                             "k": f"eval/{path.name}"})
            chunks = READER.chunks(doc_type, path.read_bytes())
            vectors = await embeddings(http, key, dims).embed([READER.embedding_text(c) for c in chunks],
                                                              {"tenant_id": str(tenant), "purpose": "eval"})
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
