from functools import lru_cache

from hisar_core.config import CoreSettings


class AgentSettings(CoreSettings):
    """agent-service: çekirdekten fazlasına ihtiyacı yok.

    Master key, Keycloak sırları, operatör bağlantısı burada TANIMSIZ — bu yüzden
    ortak .env'de dursalar bile yüklenmezler (security Z4, ADR-009).
    """

    # Ajan araçları (1.5): rag-service iç ağda, servis belirteciyle. Model anahtarı değil.
    rag_service_url: str = "http://localhost:8200"
    rag_service_token: str | None = None


@lru_cache
def get_agent_settings() -> AgentSettings:
    return AgentSettings()
