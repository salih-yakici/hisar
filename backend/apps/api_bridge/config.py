"""api-bridge ayarları (ADR-051): müşterinin REST API'sini MCP sunucusu olarak sunar.

Veritabanına kendi süreç kullanıcısıyla (hisar_svc_api_bridge, RLS) bağlanır: bağlantıyı ve uçlarını okur, yalnızca
ucun sağlık sütunlarını (`api_operations.health*`, ARC) yazar. Dış istek yalnızca çıkış vekilinden
(mcp-egress; iç / özel adresleri o reddeder) — istemci ortamdaki vekil ayarına güvenmez, vekili açıkça kullanır.
"""
from functools import lru_cache

from hisar_core.config import CoreSettings


class BridgeSettings(CoreSettings):
    api_bridge_secret: str | None = None      # LiteLLM → köprü bağlantı belirteçlerinin türetme anahtarı
    api_bridge_token_portal: str | None = None  # portal-api → köprü servis belirteci (SG F1.4: ayrı iş, ayrı sır)
    api_bridge_token_portal_previous: str | None = None     # döndürme örtüşmesi (SG F2 P2)
    api_secrets_key: str | None = None        # müşterinin API sırrı (AES-GCM; portal şifreler, köprü çözer)
    egress_proxy: str | None = None           # http://mcp-egress:3128 — sunucuda zorunlu (make check-env)
    mcp_dev_hosts: str = ""                   # geliştirme: düz http'ye izinli ana makineler (mcp-demo)
    spec_fetch_max_bytes: int = 2_000_000
    # MCP ucunun kabul ettiği Host başlıkları (DNS rebinding koruması, M3): LiteLLM köprüye iç adıyla gelir
    api_bridge_hosts: str = "api-bridge:8500,api-bridge"


@lru_cache
def get_bridge_settings() -> BridgeSettings:
    return BridgeSettings()
