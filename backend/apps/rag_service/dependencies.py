"""rag-service süreci (knowledge): bağlama, port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4)."""
from collections.abc import Awaitable, Callable, Iterable, Mapping
from uuid import UUID

import httpx
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.datastructures import State

from apps.rag_service.config import RagSettings, get_rag_settings
from hisar_core.limits import Limit
from hisar_core.ratelimit import RedisRateLimiter
from modules.inference.adapters.litellm_embeddings import LiteLLMEmbeddings
from modules.inference.adapters.litellm_rerank import LiteLLMRerank
from modules.inference.adapters.toml_catalog import catalog
from modules.knowledge.adapters.dbos_ingest_queue import DbosIngestQueue
from modules.knowledge.adapters.gateway_reranker import GatewayReranker
from modules.knowledge.adapters.litellm_query_embedder import LiteLLMQueryEmbedder
from modules.knowledge.adapters.no_reranker import NoReranker
from modules.knowledge.adapters.pg_unit import PgKnowledgeScope
from modules.knowledge.adapters.pg_vector_index import PgVectorIndexScope
from modules.knowledge.adapters.s3_raw import S3ObjectStore
from modules.knowledge.api.deps import caller_key
from modules.knowledge.contract import WORKFLOW_CLASSES as KNOWLEDGE_WORKFLOWS
from modules.knowledge.domain.search import ALL_LISTS, Hit, RankList, SearchQuery
from modules.knowledge.ports import Reranker
from modules.knowledge.services.collections_service import CollectionsService
from modules.knowledge.services.documents_service import DocumentsService
from modules.knowledge.services.public_api import RagApi
from modules.knowledge.services.search_service import SearchService
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.contract import WORKFLOW_CLASSES as PLATFORM_WORKFLOWS

# Kuyruğa koyduğu iş akışları → DBOS sınıfı (ADR-096; tests/test_workflow_wiring.py)
WORKFLOW_CLASSES = {**KNOWLEDGE_WORKFLOWS, **PLATFORM_WORKFLOWS}

RERANKERS = ("none", "litellm")
RerankerFor = Callable[[str], Reranker]


def build_reranker(settings: RagSettings, http: httpx.AsyncClient) -> RerankerFor:
    """Çağıranın anahtarı → yeniden sıralayıcı (RR K1: kurum anahtarı, ADR-009). Açılışta bir kez: `litellm` kipinde
    `reranker` rolü katalogda yoksa süreç açılmaz (yapılandırma hatası)."""
    if settings.reranker not in RERANKERS:
        raise RuntimeError(f"RERANKER={settings.reranker!r} tanımsız; seçenekler: {', '.join(RERANKERS)}")
    if settings.reranker == "none":
        return lambda key: NoReranker()
    cat = catalog(settings.models_file, settings.model_backend)
    model, spec = cat.name("reranker"), cat.model("reranker").spec
    formats = spec.get("rerank_query", "{query}"), spec.get("rerank_document", "{document}")
    return lambda key: GatewayReranker(LiteLLMRerank(http, key, model, settings.rerank_timeout_s, *formats))




def build_search_service(request: Request) -> SearchService:
    """Her istek için: sorgu gömmesi çağıranın müşteri anahtarıyla (ADR-009; agent-service ve portal "Arama dene",
    M2 adım 5 — sistem anahtarına düşüş yok). Başlık yalnızca servis belirteci doğrulanmış isteklerde okunur."""
    s = get_rag_settings()
    key = caller_key(request)
    cat = catalog(s.models_file, s.model_backend)
    embedder = LiteLLMQueryEmbedder(LiteLLMEmbeddings(request.app.state.http, key, cat.name("embedding"),
                                                      cat.dimensions()))
    limits = PgTenantLimits(request.app.state.sessions, request.app.state.limit_defaults)
    return SearchService(PgVectorIndexScope(request.app.state.sessions), embedder, request.app.state.reranker(key),
                         limits, s.candidates_per_list, s.fts_weight)


def build_public_api(state: State, settings: RagSettings) -> RagApi:
    """Genel RAG API'si (M2 adım 6): knowledge'ın kendi kiracı işlemi, kurallar portalla aynı servislerde."""
    scope = PgKnowledgeScope(state.sessions, state.limit_defaults, state.jobs_client, audit=PgAuditLog,
                             idempotency=PgIdempotency)
    store, limiter = S3ObjectStore(state.documents_bucket), RedisRateLimiter(state.redis, "rag:")
    cat = catalog(settings.models_file, settings.model_backend)
    model, dims = cat.name("embedding"), cat.dimensions()
    limits = PgTenantLimits(state.sessions, state.limit_defaults)

    def search(key: str) -> SearchService:
        embedder = LiteLLMQueryEmbedder(LiteLLMEmbeddings(state.http, key, model, dims))
        return SearchService(PgVectorIndexScope(state.sessions), embedder, state.reranker(key), limits,
                             settings.candidates_per_list, settings.fts_weight)

    return RagApi(scope, CollectionsService(scope),
                  DocumentsService(scope, store, DbosIngestQueue(state.jobs_client), limiter,
                                   settings.document_view_max_sections),
                  search, limiter)


# --- Ölçüm betikleri (evals/search, H19 bileşen katmanı): üretimdeki arama hattı, sınırsız kısıtla ----------------


class _NoLimit:
    async def get(self, tenant_id: UUID, limit: Limit) -> int:
        return 50

    async def effective(self, tenant_id: UUID) -> Mapping[Limit, int]:
        return dict.fromkeys(Limit, 50)


def eval_search(sessions: async_sessionmaker[AsyncSession], http: httpx.AsyncClient, key: str, settings: RagSettings,
                reranker: Reranker | None = None) -> Callable[..., Awaitable[list[Hit]]]:
    """`await search(tenant, collection_ids, metin, lists=("vector", "turkish", "simple"), top_k=8)` → Hit listesi.
    `reranker`: yoksa RRF sırası (ölçüm betikleri yeniden sıralayıcıyı ayrıca verir, RR K3)."""
    cat = catalog(settings.models_file, settings.model_backend)
    model, dims = cat.name("embedding"), cat.dimensions()
    service = SearchService(PgVectorIndexScope(sessions),
                            LiteLLMQueryEmbedder(LiteLLMEmbeddings(http, key, model, dims)),
                            reranker or NoReranker(), _NoLimit(), settings.candidates_per_list, settings.fts_weight)

    async def search(tenant: UUID, collection_ids: Iterable[UUID], text: str, lists: Iterable[str] = tuple(ALL_LISTS),
                     top_k: int = 8) -> list[Hit]:
        return await service.search(SearchQuery(tenant, tuple(collection_ids), text, (), top_k,
                                                tuple(RankList(n) for n in lists)))
    return search
