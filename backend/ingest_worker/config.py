"""ingest-worker ayarları: yalnızca kendi alanları (security Z4). Master key, Keycloak sırları YOK."""
from functools import lru_cache

from pydantic import Field

from hisar_core.config import CoreSettings


class IngestSettings(CoreSettings):
    redis_url: str = "redis://localhost:6379/0"          # ACL kullanıcısı: ingest (yalnızca arq:*)
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "ingest"                       # doküman kovasını okur/siler, yazamaz
    minio_secret_key: str | None = None
    minio_bucket: str = "documents"
    minio_secure: bool = False
    # ADR-009 istisnası: indeksleme gömmesi platform maliyeti, sistem anahtarıyla (docs/05)
    system_ingest_key: str | None = None
    embedding_dimensions: int = 1024
    # Sunucuda vLLM /metrics: kuyruk derinliği eşiği aşılınca gömme bekler (docs/11). Yerelde boş.
    vllm_metrics_url: str | None = None
    max_attempts: int = 5
    # Asistan koşu özetlerinin saklama süresi (ADR-031): sağlık ekranı en çok bu kadar geriye bakar
    assistant_run_retention_days: int = Field(default=90, ge=1, le=730)


@lru_cache
def get_ingest_settings() -> IngestSettings:
    return IngestSettings()
