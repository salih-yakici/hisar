"""ops-api süreç ayarları (DZ4 adım 6): operatör kimliği ve operatör aracının HTTP istemcisi. Konsolun sırları
`OpsSettings`'te (tanım BK adım 5'e kadar `apps.shared.config`'te)."""
from functools import lru_cache

# BK adım 5'te silinir
from apps.shared.config import OpsSettings as OpsSettings

# BK adım 5'te silinir
from apps.shared.config import get_ops_settings as get_ops_settings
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
