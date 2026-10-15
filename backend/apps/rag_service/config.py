"""rag-service ayarları: yalnızca kendi alanları (security Z4). Master key, Keycloak sırları YOK."""
from functools import lru_cache

from hisar_core.config import CoreSettings


class RagSettings(CoreSettings):
    # Servisler arası belirteç: rag-service yalnızca iç ağda, bu başlıkla çağrılır (docs/03)
    rag_service_token: str | None = None
    # Sorgu gömmesi: indeksleme ile aynı embedding'e kısıtlı sistem anahtarı (docs/05)
    system_ingest_key: str | None = None
    embedding_dimensions: int = 1024
    # none: yerel (Ollama'da yeniden sıralayıcı yok, docs/04). Sunucuda 1.9'da litellm eklenir.
    reranker: str = "none"
    candidates_per_list: int = 50          # docs/06: her liste top 50
    # RRF'de FTS listelerinin ağırlığı (vektör = 1). make eval-search ile ölçülerek değiştirilir.
    fts_weight: float = 0.5


@lru_cache
def get_rag_settings() -> RagSettings:
    return RagSettings()
