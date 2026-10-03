"""Bağlama: port → adaptör. Somut sınıfları bilen tek yer (docs/14)."""
from fastapi import Depends, Request

from rag_service.adapters.embedder import LiteLLMQueryEmbedder
from rag_service.adapters.limits_db import DbTenantLimits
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


def get_embedder(request: Request) -> QueryEmbedder:
    s = get_rag_settings()
    return LiteLLMQueryEmbedder(request.app.state.http, s.system_ingest_key or "", s.embedding_dimensions)


def get_limits(request: Request) -> TenantLimits:
    return DbTenantLimits(request.app.state.sessions, request.app.state.limit_defaults)


def get_search_service(
    request: Request,
    index: ChunkIndex = Depends(get_index),
    embedder: QueryEmbedder = Depends(get_embedder),
    limits: TenantLimits = Depends(get_limits),
) -> SearchService:
    s = get_rag_settings()
    return SearchService(index, embedder, request.app.state.reranker, limits, s.candidates_per_list, s.fts_weight)
