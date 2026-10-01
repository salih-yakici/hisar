"""Ayarlar: servis başına ayrı sınıf, yalnızca ihtiyaç duyulan alanlar (security Z4).

Bir sırrın alanı bir serviste tanımlı değilse o servis onu yüklemez — ortak .env
dosyasında dursa bile. Sunucuda her servise yalnızca kendi değişkenleri verilir
(docs/08-dagitim.md › Sırlar).

  CoreSettings     tüm servisler: DB, kısıtlar, gateway adresi
  AgentSettings    agent_service/config.py — çekirdekten fazlası YOK (master key yok)
  PortalSettings   portal_api/config.py — oturum, Keycloak portal istemcisi, LiteLLM master key
  OpsSettings      portal_api/config.py — operatör aracı: Keycloak yönetim sırrı, hisar_ro, SMTP
"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Yerelde tek .env kaynağı infra/ altında; ortam değişkenleri her zaman önceliklidir.
INFRA_DIR = Path(__file__).resolve().parents[2] / "infra"
ENV_FILE = INFRA_DIR / ".env"


class CoreSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    # Uygulama: hisar_app (RLS'e tabi, tablo sahibi değil — ADR-010)
    database_url: str | None = None
    # Göçler: hisar_owner (tablo sahibi, DDL)
    migration_database_url: str | None = None

    # Gateway adresi. Anahtar alanı bilinçli olarak YOK: servisler müşterinin
    # anahtarını aşağıya geçirir (ADR-009).
    litellm_base_url: str = "http://localhost:4000"
    litellm_timeout_s: float = 120.0

    # Platform varsayılan kısıtları (docs/11-kisitlar.md)
    limits_file: Path = INFRA_DIR / "limits.toml"


@lru_cache
def get_settings() -> CoreSettings:
    return CoreSettings()
