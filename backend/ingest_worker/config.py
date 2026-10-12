"""ingest-worker ayarları: yalnızca kendi alanları (security Z4). Master key, Keycloak sırları YOK."""
from functools import lru_cache

from pydantic import Field

from hisar_core.config import CoreSettings


class IngestSettings(CoreSettings):
    redis_url: str = "redis://localhost:6379/0"          # ACL kullanıcısı: ingest (yalnızca arq:*)
    objectstore_endpoint: str = "localhost:9000"          # RustFS (ADR-028)
    objectstore_secure: bool = False
    documents_store_user: str = "ingest"                  # doküman kovasını okur/siler, yazamaz
    documents_store_secret: str | None = None
    documents_bucket: str = "documents"
    sandbox_bucket: str = "sandbox"                       # ADR-042: süresi dolan ham ek ve üretilen dosyalar silinir
    # ADR-009 istisnası: indeksleme gömmesi platform maliyeti, sistem anahtarıyla (docs/05)
    system_ingest_key: str | None = None
    embedding_dimensions: int = 1024
    # Sunucuda vLLM /metrics: kuyruk derinliği eşiği aşılınca gömme bekler (docs/11). Yerelde boş.
    vllm_metrics_url: str | None = None
    max_attempts: int = 5
    # Asistan koşu özetlerinin saklama süresi (ADR-031): sağlık ekranı en çok bu kadar geriye bakar
    assistant_run_retention_days: int = Field(default=90, ge=1, le=730)
    # Soru konuları (ADR-033): portal ile aynı değerler (QUESTION_RETENTION_DAYS, QUESTION_TOPIC_MIN_PEOPLE)
    question_retention_days: int = Field(default=30, ge=1, le=365)
    question_topic_min_people: int = Field(default=5, ge=2, le=100)
    question_topic_similarity: float = Field(default=0.80, gt=0, lt=1)


@lru_cache
def get_ingest_settings() -> IngestSettings:
    return IngestSettings()
