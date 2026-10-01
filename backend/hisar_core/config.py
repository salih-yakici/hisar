from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Tek .env kaynağı infra/ altında; ortam değişkenleri her zaman önceliklidir.
_ENV_FILE = Path(__file__).resolve().parents[2] / "infra" / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, extra="ignore")

    # Uygulama: hisar_app (RLS'e tabi, tablo sahibi değil — ADR-010)
    database_url: str
    # Göçler: hisar_owner (tablo sahibi, DDL)
    migration_database_url: str


@lru_cache
def get_settings() -> Settings:
    return Settings()
