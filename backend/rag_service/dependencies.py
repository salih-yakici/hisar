"""Bağlama: port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4)."""
from fastapi import Depends, Request

from modules.inference.adapters.litellm_embeddings import LiteLLMEmbeddings
from modules.inference.adapters.toml_catalog import catalog
from modules.platform.adapters.pg_limits import PgTenantLimits
from rag_service.adapters.embedder import LiteLLMQueryEmbedder
from rag_service.adapters.pg_index import PgChunkIndex
from rag_service.adapters.rerankers import NoReranker
from rag_service.config import get_rag_settings
from rag_service.ports import ChunkIndex, QueryEmbedder, Reranker, TenantLimits
from rag_service.services.search_service import SearchService

RERANKERS = {"none": NoReranker}


def build_reranker(name: str) -> Reranker:
    if name not in RERANKERS:
        raise RuntimeError(f"RERANKER={name!r} tanımsız; seçenekler: {', '.join(RERANKERS)}")
    return RERANKERS[name]()


def get_index(request: Request) -> ChunkIndex:
    return PgChunkIndex(request.app.state.sessions)


CALLER_KEY_HEADER = "x-hisar-caller-key"


def get_embedder(request: Request) -> QueryEmbedder:
    """Çağıranın müşteri anahtarı geldiyse gömme onunla (agent-service, ADR-009); yoksa sistem anahtarı
    (portal "Arama dene", docs/05). Başlık yalnızca servis belirteci doğrulanmış isteklerde okunur."""
    s = get_rag_settings()
    key = request.headers.get(CALLER_KEY_HEADER, "").strip() or s.system_ingest_key or ""
    model = catalog(s.models_file, s.model_backend).name("embedding")
    return LiteLLMQueryEmbedder(LiteLLMEmbeddings(request.app.state.http, key, model, s.embedding_dimensions))


def get_limits(request: Request) -> TenantLimits:
    return PgTenantLimits(request.app.state.sessions, request.app.state.limit_defaults)


def get_search_service(
    request: Request,
    index: ChunkIndex = Depends(get_index),
    embedder: QueryEmbedder = Depends(get_embedder),
    limits: TenantLimits = Depends(get_limits),
) -> SearchService:
    s = get_rag_settings()
    return SearchService(index, embedder, request.app.state.reranker, limits, s.candidates_per_list, s.fts_weight)
