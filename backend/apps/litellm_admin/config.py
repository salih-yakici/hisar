"""litellm-admin ayarları (SG F1.8): LiteLLM ana anahtarını taşıyan tek süreç (ops-api dışında). Veritabanı yok."""
from functools import lru_cache

from hisar_core.config import CoreSettings


class AdminGateSettings(CoreSettings):
    litellm_master_key: str | None = None
    litellm_admin_token_portal: str | None = None     # portal-api → litellm-admin (çift başına belirteç, SG F1.4)
    litellm_admin_token_portal_previous: str | None = None    # döndürme örtüşmesi (SG F2 P2)


@lru_cache
def get_admin_gate_settings() -> AdminGateSettings:
    return AdminGateSettings()
