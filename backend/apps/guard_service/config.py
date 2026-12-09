"""guard-service ayarları (KS, ADR-104): yalnızca kendi alanları (security Z4). LiteLLM ana anahtarı ve Keycloak
sırları YOK; yargıç çağrısı kurumun takımındaki anahtarla (K1)."""
from functools import lru_cache
from pathlib import Path

from hisar_core.config import INFRA_DIR, CoreSettings


class GuardSettings(CoreSettings):
    # LiteLLM → geçit koruma ucu (`x-api-key`); döndürmede önceki değer bir süre geçerli (SG F2 P2)
    guard_gateway_secret: str | None = None
    guard_gateway_secret_previous: str | None = None
    # Servisler arası belirteçler, çağıran başına (SG F1.4): portal-api Dene'si, agent-service / runs-worker kuralları
    guard_token_portal: str | None = None
    guard_token_agent: str | None = None
    guard_token_runs: str | None = None
    guard_token_ops: str | None = None            # ops-api: koruma modeli kartının durum bilgisi (KS adım 11)
    guard_token_portal_previous: str | None = None
    guard_token_agent_previous: str | None = None
    guard_token_runs_previous: str | None = None
    guard_token_ops_previous: str | None = None
    # Koruma belirtecinin açık anahtarları (JWKS, sır değil): agent-service `guard-agent`, runs-worker `guard-runs`
    guard_job_jwks: str | None = None
    guard_redis_url: str | None = None            # guard kullanıcısı: yalnızca guard:*
    # Kurumun yargıç anahtarı (K1): LiteLLM yönetimi kural denetimli geçitten (litellm-admin, adım 9a), kendi belirteci
    litellm_admin_url: str = "http://litellm-admin:8700"
    litellm_admin_token: str | None = None
    catalog_dir: Path = INFRA_DIR.parent / "catalog"

    def gateway_secrets(self) -> tuple[str | None, ...]:
        return self.guard_gateway_secret, self.guard_gateway_secret_previous

    def service_tokens(self) -> dict[str, tuple[str | None, ...]]:
        return {"portal-api": (self.guard_token_portal, self.guard_token_portal_previous),
                "agent-service": (self.guard_token_agent, self.guard_token_agent_previous),
                "runs-worker": (self.guard_token_runs, self.guard_token_runs_previous),
                "ops-api": (self.guard_token_ops, self.guard_token_ops_previous)}


@lru_cache
def get_guard_settings() -> GuardSettings:
    return GuardSettings()
