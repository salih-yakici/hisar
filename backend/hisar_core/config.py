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


@lru_cache
def get_settings() -> Settings:
    return Settings()
