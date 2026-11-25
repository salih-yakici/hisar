"""Ayarlar: süreç başına ayrı sınıf, yalnızca ihtiyaç duyulan alanlar (security Z4).

Bir sırrın alanı bir süreçte tanımlı değilse o süreç onu yüklemez — ortak .env dosyasında dursa bile. Sunucuda her
sürece yalnızca kendi değişkenleri verilir (docs/08-dagitim.md › Sırlar).

`CoreSettings` her sürecin ortak tabanıdır (veritabanı, kısıtlar, geçit adresi; geçit anahtarı yok, ADR-009). Her
süreç kendi sınıfını `apps/<süreç>/config.py`'de bu tabandan türetir ve yalnızca kendi alanlarını ekler; portal-api ile
ops-api'nin ortak sınıfı `apps/shared/config.py`'dedir (ADR-069 ek 1). LiteLLM ana anahtarı yalnızca litellm-admin
sürecinin ayarındadır (SG F1.8).
"""
from functools import lru_cache
from pathlib import Path
from typing import TypedDict
from zoneinfo import available_timezones

from pydantic import field_validator
from pydantic.fields import FieldInfo
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from hisar_core.vault import DbCredentials, OpenBaoSecrets, VaultConfig

# Gevşek ortamlar: yerel geliştirme ve VLAN'da deneme; başka her değer (staging, prod) sıkı denetlenir. Ölçüt
# `infra/env_secrets.py` `RELAXED_ENVS` ile aynı (`tests/test_crypto_feature_gates.py` denetler; DZ3 A5).
RELAXED_ENVS = ("local", "test")
# Yerelde tek .env kaynağı infra/ altında; ortam değişkenleri her zaman önceliklidir.
INFRA_DIR = Path(__file__).resolve().parents[2] / "infra"
ENV_FILE = INFRA_DIR / ".env"


@lru_cache
def vault_secrets() -> OpenBaoSecrets | None:
    """Sürecin kasa istemcisi (tek giriş, belirteç paylaşılır); kasa yapılandırılmamışsa None."""
    config = VaultConfig.from_env()
    return OpenBaoSecrets(config) if config else None


@lru_cache
def vault_values() -> dict[str, str]:
    """Servisin kasadaki sırrı (SG F1, ADR-091), süreç başına bir kez; kasa yapılandırılmamışsa boş. Yapılandırılmış
    ama ulaşılamıyorsa servis açılmaz (`VaultError`)."""
    secrets = vault_secrets()
    return secrets.service_secrets() if secrets else {}


@lru_cache
def db_credentials() -> DbCredentials | None:
    """Servisin veritabanı kullanıcısı ve kasadaki parolası (SR): kasa açık ve `DATABASE_ROLE` tanımlıysa; değilse
    `DATABASE_URL`'deki statik kullanıcı (yerel test, CI, kasa öncesi kurulum)."""
    role, secrets = get_settings().database_role, vault_secrets()
    return DbCredentials(secrets, role) if role and secrets else None


class OpenBaoSettingsSource(PydanticBaseSettingsSource):
    """Ayar alanlarını kasadan doldurur (anahtar = ortam değişkeni adı, ör. `LITELLM_MASTER_KEY`). Sıra: ortam >
    kasa > .env dosyası — yerel test ve CI ortamla ezer; sunucuda uygulama sırrı yalnızca kasada."""

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[object, str, bool]:
        return None, field_name, False

    def __call__(self) -> dict[str, object]:
        values = vault_values()
        return {name: values[name.upper()] for name in self.settings_cls.model_fields if name.upper() in values}


class LogSettings(BaseSettings):
    """Log ayarı: kasa kaynağı olmadan okunur (`configure_logging` kasadan ve ayar önbelleğinden önce koşar; kasa
    okuyucu yan konteyner de kullanır)."""
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    log_level: str = "INFO"


class CoreSettings(LogSettings):

    @classmethod
    def settings_customise_sources(cls, settings_cls: type[BaseSettings], init_settings: PydanticBaseSettingsSource,
                                   env_settings: PydanticBaseSettingsSource,
                                   dotenv_settings: PydanticBaseSettingsSource,
                                   file_secret_settings: PydanticBaseSettingsSource
                                   ) -> tuple[PydanticBaseSettingsSource, ...]:
        return init_settings, env_settings, OpenBaoSettingsSource(settings_cls), dotenv_settings, file_secret_settings

    # Uygulama: hisar_app (RLS'e tabi, tablo sahibi değil — ADR-010)
    database_url: str | None = None
    # Kasanın veritabanı rolü (SG F1.6, SR): tanımlıysa DATABASE_URL'de kullanıcı yok; süreç kullanıcısı ve döndürülen
    # parolası kasanın sabit rolünden gelir
    database_role: str | None = None
    # Göçler: hisar_owner (tablo sahibi, DDL)
    migration_database_url: str | None = None
    # DBOS sistem tabloları için ayrı küçük havuz (hisar_core/jobs.py, H17); uygulama havuzunu tüketmez
    dbos_sys_db_pool_size: int = 5
    # LangGraph checkpoint havuzu, kurum ve süreç başına bağlantı (ADR-064): kurumda 10 eşzamanlı koşunun yazımı
    checkpoint_pool_max: int = 5

    # Kurum belirteci (SG F2): iss'in tabanı Keycloak'ın genel adresi, JWKS arka kanaldan (iç adres)
    keycloak_public_url: str = "http://localhost:8180"
    keycloak_internal_url: str | None = None

    # Gateway adresi. Anahtar alanı bilinçli olarak YOK: servisler müşterinin
    # anahtarını aşağıya geçirir (ADR-009).
    litellm_base_url: str = "http://localhost:4000"
    litellm_timeout_s: float = 120.0
    # Kısa geçit çağrıları (rag-service gömme / sıralama, voice-service yönetim): uzun sohbet süresini beklemez
    litellm_short_timeout_s: float = 30.0
    # Ses modeli çağrısı (sn): 25 MB'lık kaydın transkripsiyonu ya da 4000 karakterin seslendirmesi (portal, voice)
    speech_timeout_s: float = 120.0

    # Servisler arası HTTP (sn): rag-service araması, API köprüsü, sandbox-service çağrısı
    internal_http_timeout_s: float = 30.0
    # sandbox-service oturum açılışı (sn): görüntü çekme ve hazır olma beklemesi dahil
    sandbox_open_timeout_s: float = 180.0
    # sandbox-service istemcisinin varsayılan süresi (sn; komut çağrısı süreyi istek başına uzatır)
    sandbox_http_timeout_s: float = 60.0

    # 3. tur Z1 (ikinci savunma hattı): konteynerde ters proxy yapılandırması bozulsa bile
    # /metrics ve API belgeleri dışarıdan ulaşılamaz. metrics_port verilirse /metrics ana
    # uygulamada YOK, ayrı iç portta; expose_api_docs=false ise /docs ve /openapi.json yok.
    metrics_port: int | None = None
    expose_api_docs: bool = True

    # Kurulum ortamı (HISAR_ENV, compose uygulama servislerine verir): gevşek olmayan ortamda kasasız açılış yok
    # (ANAYASA §7.16, DZ3 A5; `hisar_core.crypto.make_crypto`)
    hisar_env: str = "local"
    # Kurulumun varsayılan saat dilimi (IANA; DEFAULT_TIMEZONE ile değişir): saat dilimi ayarlamamış kurumlar için
    # (ANAYASA §7.15, DZ3 A5). Saat dilimi değişmezi kodda yalnızca burada (tests/test_code_standard.py).
    default_timezone: str = "Europe/Istanbul"

    @field_validator("default_timezone")
    @classmethod
    def _iana_timezone(cls, value: str) -> str:
        """IANA'da olmayan ad süreci açılışta durdurur (yoksa ilk saat dilimi kullanımında `ZoneInfoNotFoundError`)."""
        if value not in available_timezones():
            raise ValueError("DEFAULT_TIMEZONE IANA saat dilimi adı olmalı (Bölge/Şehir)")
        return value

    # Platform varsayılan kısıtları (docs/11-kisitlar.md)
    limits_file: Path = INFRA_DIR / "limits.toml"

    # Model kataloğu (ADR-026, ANAYASA §7.5): rol → dışarıya görünen ad (inference sözleşmesi)
    models_file: Path = INFRA_DIR / "models.toml"
    model_backend: str = "ollama"


class DocsUrls(TypedDict, total=False):
    docs_url: str | None
    redoc_url: str | None
    openapi_url: str | None


def docs_urls(*, expose: bool) -> DocsUrls:
    """FastAPI belge uçları; kapalıysa hiç tanımlanmaz (scripts/openapi.py app.openapi() kullanır)."""
    return {} if expose else {"docs_url": None, "redoc_url": None, "openapi_url": None}


def required(value: str | None, name: str) -> str:
    """Zorunlu ayar: tanımsız ya da boşsa RuntimeError (`name` ortam değişkeninin adı)."""
    if not value:
        raise RuntimeError(f"{name} tanımlı değil (infra/.env ya da kasa)")
    return value


@lru_cache
def get_settings() -> CoreSettings:
    return CoreSettings()


def relaxed_env() -> bool:
    """Yerel geliştirme ya da test kurulumu mu (kasasız yerel şifreleme yalnızca burada)."""
    return get_settings().hisar_env in RELAXED_ENVS
