"""rag-service süreci (knowledge): bağlama, port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4)."""
from fastapi import Request

from apps.rag_service.config import get_rag_settings
from hisar_core.errors import AppError
from modules.inference.adapters.litellm_embeddings import LiteLLMEmbeddings
from modules.inference.adapters.toml_catalog import catalog
from modules.knowledge.adapters.pg_vector_index import PgVectorIndexScope
from modules.knowledge.adapters.query_embedder import LiteLLMQueryEmbedder
from modules.knowledge.adapters.rerankers import NoReranker
from modules.knowledge.ports import Reranker
from modules.knowledge.services.search_service import SearchService
from modules.platform.adapters.pg_limits import PgTenantLimits

RERANKERS = {"none": NoReranker}


def build_reranker(name: str) -> Reranker:
    if name not in RERANKERS:
        raise RuntimeError(f"RERANKER={name!r} tanımsız; seçenekler: {', '.join(RERANKERS)}")
    return RERANKERS[name]()


CALLER_KEY_HEADER = "x-hisar-caller-key"


def build_search_service(request: Request) -> SearchService:
    """Her istek için: sorgu gömmesi çağıranın müşteri anahtarıyla (ADR-009; agent-service ve portal "Arama dene",
    M2 adım 5 — sistem anahtarına düşüş yok). Başlık yalnızca servis belirteci doğrulanmış isteklerde okunur."""
    s = get_rag_settings()
    key = request.headers.get(CALLER_KEY_HEADER, "").strip()
    if not key:
        raise AppError("validation_error", 422, "Sorgu gömmesi için çağıranın anahtarı (X-Hisar-Caller-Key) gerekli")
    model = catalog(s.models_file, s.model_backend).name("embedding")
    embedder = LiteLLMQueryEmbedder(LiteLLMEmbeddings(request.app.state.http, key, model, s.embedding_dimensions))
    limits = PgTenantLimits(request.app.state.sessions, request.app.state.limit_defaults)
    return SearchService(PgVectorIndexScope(request.app.state.sessions), embedder, request.app.state.reranker, limits,
                         s.candidates_per_list, s.fts_weight)
