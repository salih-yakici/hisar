from functools import lru_cache
from pathlib import Path

from hisar_core.config import INFRA_DIR, CoreSettings


class AgentSettings(CoreSettings):
    """agent-service: çekirdekten fazlasına ihtiyacı yok.

    Master key, Keycloak sırları, operatör bağlantısı burada TANIMSIZ — bu yüzden
    ortak .env'de dursalar bile yüklenmezler (security Z4, ADR-009).
    """

    # Ajan araçları (1.5): rag-service iç ağda, servis belirteciyle. Model anahtarı değil.
    rag_service_url: str = "http://localhost:8200"
    rag_service_token: str | None = None
    # Skill yönergeleri (catalog/skills/*.yaml, 1.10.4); konteynerde salt okunur bağlanır
    catalog_dir: Path = INFRA_DIR.parent / "catalog"
    # Platform anahtarı: asistan cevapları yazıldıkça aksın mı (asistan başına `stream` ile birlikte)
    chat_streaming: bool = True
    # İstek gövdesi üst sınırı: Traefik buffering yanıtı da tamponladığı için sınır uygulamada (akış)
    max_body_bytes: int = 10_485_760
    # Sandbox (ADR-042): kod çalıştırma; iç ağda, servis belirteciyle. Yoksa kod araçları hiç verilmez
    sandbox_service_url: str | None = None
    sandbox_service_token: str | None = None
    # Sandbox dosyaları: agent-files kullanıcısı (ham eki oku, üretilen dosyayı yaz; başka yetki yok)
    minio_endpoint: str = "localhost:9000"
    minio_secure: bool = False
    sandbox_files_user: str = "agent-files"
    sandbox_files_secret: str | None = None
    sandbox_bucket: str = "sandbox"


@lru_cache
def get_agent_settings() -> AgentSettings:
    return AgentSettings()
