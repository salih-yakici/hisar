"""portal-api süreç ayarları: ayar sınıfı ortak pakette (`apps.shared.config`), süreç başına tek örnek burada."""
from functools import lru_cache

from apps.shared.config import PortalSettings


@lru_cache
def get_portal_settings() -> PortalSettings:
    return PortalSettings()
