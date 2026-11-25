"""portal-api süreç ayarları: ayar sınıfı ortak pakette (`apps.shared.config`), süreç başına tek örnek burada."""
from functools import lru_cache

# BK adım 5'te silinir
from apps.shared.config import OpsSettings as OpsSettings

# BK adım 5'te silinir (yeniden dışa aktarım; adım 5'te düz içe aktarmaya döner)
from apps.shared.config import PortalSettings as PortalSettings

# BK adım 5'te silinir
from apps.shared.config import get_ops_settings as get_ops_settings


@lru_cache
def get_portal_settings() -> PortalSettings:
    return PortalSettings()
