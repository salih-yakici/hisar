"""ops-api süreç ayarları (DZ4 adım 6): operatör konsolu ve aracının sırları (`OpsSettings`, ortak `PortalSettings`'in
alt sınıfı), operatör kimliği ve operatör aracının HTTP istemcisi."""
from functools import lru_cache
from pathlib import Path

from apps.shared.config import PortalSettings
from hisar_core.config import INFRA_DIR, CoreSettings


class OpsSettings(PortalSettings):
    """Operatör aracı (python -m apps.ops_api.cli). Web süreci bu alanları YÜKLEMEZ."""

    # LiteLLM ana anahtarı: operatör süreci doğrudan (litellm-admin dışında tek sahip, SG F1.8)
    litellm_master_key: str | None = None
    # Kurum realm şablonu (YT1, ADR-092): kapsayıcıda /etc/hisar/keycloak (compose), yerelde infra/keycloak-templates
    tenant_realm_template: Path = INFRA_DIR / "keycloak-templates" / "tenant-realm.json"
    portal_backchannel_logout_url: str = "http://portal-api:8100/auth/backchannel-logout"   # Keycloak → portal-api

    def litellm_admin(self) -> tuple[str, str]:
        return self.litellm_base_url, self.litellm_master_key or ""

    # Kiracılar arası dizini salt okunur rolle okur (ADR-014)
    ops_database_url: str | None = None
    # Operatör konsolu (ADR-029): ayrı realm + istemci, ayrı ana makine, ayrı Redis ACL kullanıcısı (ops:*)
    keycloak_ops_realm: str = "hisar-ops"
    kc_ops_client_id: str = "hisar-ops-console"
    kc_ops_client_secret: str | None = None
    ops_url: str = "http://ops.localhost:8088"          # tarayıcının gördüğü konsol adresi
    ops_redis_url: str | None = None
    ops_session_idle_s: int = 3600                       # hisar-ops realm'iyle hizalı
    ops_session_max_s: int = 28800
    # Ajan pazaryeri (MP MK2): yalnızca AÇIK anahtar — yayım mühürler, açamaz (gizli anahtar harness'te)
    marketplace_seal_public_key: str | None = None

    # Konsoldaki araç bağlantıları (operatör ayrıntıya gider). Boş = gizli. Sunucuda bunlar yalnızca VPN / SSH tüneliyle
    # açılan iç adreslerdir (bileşenlerin portları 127.0.0.1'e bağlı); konsol yalnızca bağlantı verir, vekil değildir.
    ops_link_grafana: str = "http://localhost:3001"
    ops_link_litellm: str = "http://localhost:4000/ui"
    ops_link_langfuse: str = "http://localhost:3000"
    ops_link_keycloak: str = "http://localhost:8180/admin/master/console/#/hisar"
    ops_link_prometheus: str = "http://localhost:9090"
    ops_link_alertmanager: str = "http://localhost:9093"
    ops_link_mailpit: str = "http://localhost:8025"
    # Asistan sağlığı eşikleri (ADR-032): konsolda işaretlenir; Prometheus alarmı kurumdan bağımsız (services.yml)
    ops_health_min_runs: int = 20                 # bundan az koşuda oranlar işaretlenmez (gürültü)
    ops_health_error_rate: float = 0.05           # bizim tarafımızdaki hata (model, zaman aşımı, iç, arama)
    ops_health_p95_ms: int = 30_000
    ops_health_not_found_rate: float = 0.40       # doküman eksiği işareti (kurumla konuşulacak konu)

    @property
    def ops_callback_url(self) -> str:
        return f"{self.ops_url}/api/auth/callback"


@lru_cache
def get_ops_settings() -> OpsSettings:
    return OpsSettings()


class OperatorSettings(CoreSettings):
    # Denetim kaydındaki operatör (`operator:<kullanıcı>@<makine>`): kapsayıcıda makinedeki kullanıcı ve makine adı
    # `make` ile gelir (infra/Makefile OPS_EXEC); boşsa kapsayıcının kendi kullanıcısı
    hisar_operator: str = ""
    # Operatör aracı ve konsolun genel HTTP istemcisi (sn): MCP onayı, değerlendirme kurulumu, model eşitleme
    ops_http_timeout_s: float = 60.0


@lru_cache
def get_operator_settings() -> OperatorSettings:
    return OperatorSettings()
