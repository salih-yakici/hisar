"""rag-service ayarları: yalnızca kendi alanları (security Z4). Master key, Keycloak sırları YOK."""
from functools import lru_cache

from hisar_core.config import CoreSettings


class RagSettings(CoreSettings):
    # Servisler arası belirteçler, çağıran başına (SG F1.4): rag-service yalnızca iç ağda, bu başlıkla çağrılır
    rag_token_portal: str | None = None        # portal-api
    rag_token_agent: str | None = None         # agent-service
    rag_token_runs: str | None = None          # runs-worker

    def service_tokens(self) -> dict[str, str | None]:
        return {"portal-api": self.rag_token_portal, "agent-service": self.rag_token_agent,
                "runs-worker": self.rag_token_runs}
    embedding_dimensions: int = 1024
    # none: yerel (Ollama'da yeniden sıralayıcı yok, docs/04); litellm: sunucu, `reranker` rolü (RR)
    reranker: str = "none"
    rerank_timeout_s: float = 5.0          # aşılırsa arama RRF sırasıyla döner (RR K2)
    candidates_per_list: int = 50          # docs/06: her liste top 50
    # RRF'de FTS listelerinin ağırlığı (vektör = 1). make eval-search ile ölçülerek değiştirilir.
    fts_weight: float = 0.5
    # Genel RAG API'si (M2 adım 6): yükleme kendi nesne deposu kullanıcısıyla, hız sınırı kendi Redis kullanıcısıyla
    objectstore_endpoint: str = "localhost:9000"
    objectstore_secure: bool = False
    documents_store_user: str = "rag-docs"            # doküman kovasına yazar / siler, okuyamaz
    documents_store_secret: str | None = None
    documents_bucket: str = "documents"
    rag_redis_url: str | None = None                  # rag kullanıcısı: yalnızca rag:rl:*
    document_view_max_sections: int = 2000


@lru_cache
def get_rag_settings() -> RagSettings:
    return RagSettings()
