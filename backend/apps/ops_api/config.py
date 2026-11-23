"""ops-api süreç ayarları (DZ4 adım 6): operatör kimliği ve operatör aracının HTTP istemcisi. Konsolun sırları
`apps.portal_api.config.OpsSettings`'te."""
from functools import lru_cache

from hisar_core.config import CoreSettings


class OperatorSettings(CoreSettings):
    # Denetim kaydındaki operatör (`operator:<kullanıcı>@<makine>`): kapsayıcıda makinedeki kullanıcı ve makine adı
    # `make` ile gelir (infra/Makefile OPS_EXEC); boşsa kapsayıcının kendi kullanıcısı
    hisar_operator: str = ""
    # Operatör aracı ve konsolun genel HTTP istemcisi (sn): MCP onayı, değerlendirme kurulumu, model eşitleme
    ops_http_timeout_s: float = 60.0


@lru_cache
def get_operator_settings() -> OperatorSettings:
    return OperatorSettings()
