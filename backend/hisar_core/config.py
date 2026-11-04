"""Ayarlar: servis başına ayrı sınıf, yalnızca ihtiyaç duyulan alanlar (security Z4).

Bir sırrın alanı bir serviste tanımlı değilse o servis onu yüklemez — ortak .env
dosyasında dursa bile. Sunucuda her servise yalnızca kendi değişkenleri verilir
(docs/08-dagitim.md › Sırlar).

  CoreSettings     tüm servisler: DB, kısıtlar, gateway adresi
  AgentSettings    apps.agent_service/config.py — çekirdekten fazlası YOK (master key yok)
  PortalSettings   apps/portal_api/config.py — oturum, Keycloak portal istemcisi, LiteLLM master key
  OpsSettings      apps/portal_api/config.py — operatör aracı: Keycloak yönetim sırrı, hisar_ro, SMTP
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
    # DBOS sistem tabloları için ayrı küçük havuz (hisar_core/jobs.py, H17); uygulama havuzunu tüketmez
    dbos_sys_db_pool_size: int = 5
    # LangGraph checkpoint havuzu, kurum ve süreç başına bağlantı (ADR-064): kurumda 10 eşzamanlı koşunun yazımı
    checkpoint_pool_max: int = 5

    # Gateway adresi. Anahtar alanı bilinçli olarak YOK: servisler müşterinin
    # anahtarını aşağıya geçirir (ADR-009).
    litellm_base_url: str = "http://localhost:4000"
    litellm_timeout_s: float = 120.0

    # 3. tur Z1 (ikinci savunma hattı): konteynerde ters proxy yapılandırması bozulsa bile
    # /metrics ve API belgeleri dışarıdan ulaşılamaz. metrics_port verilirse /metrics ana
    # uygulamada YOK, ayrı iç portta; expose_api_docs=false ise /docs ve /openapi.json yok.
    metrics_port: int | None = None
    expose_api_docs: bool = True

    # Platform varsayılan kısıtları (docs/11-kisitlar.md)
    limits_file: Path = INFRA_DIR / "limits.toml"

    # Model kataloğu (ADR-026, ANAYASA §7.5): rol → dışarıya görünen ad (inference sözleşmesi)
    models_file: Path = INFRA_DIR / "models.toml"
    model_backend: str = "ollama"


def docs_urls(expose: bool) -> dict:
    """FastAPI belge uçları; kapalıysa hiç tanımlanmaz (scripts/openapi.py app.openapi() kullanır)."""
    return {} if expose else {"docs_url": None, "redoc_url": None, "openapi_url": None}


@lru_cache
def get_settings() -> CoreSettings:
    return CoreSettings()
