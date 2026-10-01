from functools import lru_cache

from hisar_core.config import CoreSettings


class AgentSettings(CoreSettings):
    """agent-service: çekirdekten fazlasına ihtiyacı yok.

    Master key, Keycloak sırları, operatör bağlantısı burada TANIMSIZ — bu yüzden
    ortak .env'de dursalar bile yüklenmezler (security Z4, ADR-009).
    """


@lru_cache
def get_agent_settings() -> AgentSettings:
    return AgentSettings()
