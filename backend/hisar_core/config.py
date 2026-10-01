from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Tek .env kaynağı infra/ altında; ortam değişkenleri her zaman önceliklidir.
_INFRA = Path(__file__).resolve().parents[2] / "infra"
_ENV_FILE = _INFRA / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, extra="ignore")

    # Uygulama: hisar_app (RLS'e tabi, tablo sahibi değil — ADR-010)
    database_url: str | None = None
    # Göçler: hisar_owner (tablo sahibi, DDL)
    migration_database_url: str | None = None

    # Gateway adresi. Anahtar alanı bilinçli olarak YOK: servisler müşterinin
    # anahtarını aşağıya geçirir (ADR-009); master key yalnızca portal-api'de.
    litellm_base_url: str = "http://localhost:4000"
    litellm_timeout_s: float = 120.0

    # Platform varsayılan kısıtları (docs/11-kisitlar.md)
    limits_file: Path = _INFRA / "limits.toml"

    redis_url: str = "redis://localhost:6379/0"

    # Keycloak (ADR-013). public: tarayıcının gördüğü adres ve token issuer'ı;
    # internal: servisin arka kanaldan eriştiği adres (konteynerde farklı olur).
    keycloak_public_url: str = "http://localhost:8180"
    keycloak_internal_url: str | None = None
    keycloak_realm: str = "hisar"
    kc_portal_client_id: str = "hisar-portal"
    kc_portal_client_secret: str | None = None
    kc_admin_client_id: str = "hisar-admin"
    kc_admin_client_secret: str | None = None

    # YALNIZCA portal-api: LiteLLM yönetimi (05-litellm-gateway kural 3). agent-service okumaz.
    litellm_master_key: str | None = None
    # Operatör aracı: kiracılar arası dizini hisar_ro ile okur (ADR-014)
    ops_database_url: str | None = None
    # Bildirim e-postası (ADR-014 madde 8). Yerelde Mailpit.
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "Hisar <noreply@hisar.local>"

    # portal-api oturumu (docs/03 › Oturum ve CSRF)
    portal_url: str = "http://localhost:5173"
    portal_api_url: str = "http://localhost:8100"
    session_ttl_s: int = 8 * 3600
    login_state_ttl_s: int = 600
    session_cookie_secure: bool = False   # sunucuda true (TLS arkasında)


@lru_cache
def get_settings() -> Settings:
    return Settings()
