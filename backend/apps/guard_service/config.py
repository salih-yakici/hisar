"""guard-service ayarları (KS, ADR-104): yalnızca kendi alanları (security Z4). LiteLLM ana anahtarı ve Keycloak
sırları YOK; yargıç çağrısı kurumun takımındaki anahtarla (K1)."""
from functools import lru_cache
from pathlib import Path

from hisar_core.config import INFRA_DIR, CoreSettings


class GuardSettings(CoreSettings):
    # LiteLLM → geçit koruma ucu (`x-api-key`); döndürmede önceki değer bir süre geçerli (SG F2 P2)
    guard_gateway_secret: str | None = None
    guard_gateway_secret_previous: str | None = None
    # Servisler arası belirteçler, çağıran başına (SG F1.4): portal-api Dene'si ve durum, ops-api durum bilgisi.
    # agent-service / runs-worker yalnızca maske uçları için: web araması sorgusu (`/internal/mask`, WA) ve koşu
    # ayrıntısı (`/internal/mask-batch`, KAY); koruma denetimleri onların imzalı koruma belirteciyle geçitte
    # (KS adım 24c). İki ayrı değer: sızan çift yenilenir
    guard_token_portal: str | None = None
    guard_token_ops: str | None = None            # ops-api: koruma modeli kartının durum bilgisi (KS adım 11)
    guard_token_agent: str | None = None          # agent-service: maske uçları (WA, KAY)
    guard_token_runs: str | None = None           # runs-worker: maske uçları (WA, KAY)
    guard_token_portal_previous: str | None = None
    guard_token_ops_previous: str | None = None
    guard_token_agent_previous: str | None = None
    guard_token_runs_previous: str | None = None
    web_search_enabled: bool = False              # WA (ADR-107): açıkken agent / runs belirteçleri açılışta zorunlu
    run_detail_enabled: bool = False              # KAY (ADR-112): koşu ayrıntısı; aynı iki belirteç, aynı koşul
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
                "ops-api": (self.guard_token_ops, self.guard_token_ops_previous),
                "agent-service": (self.guard_token_agent, self.guard_token_agent_previous),
                "runs-worker": (self.guard_token_runs, self.guard_token_runs_previous)}

    def token_problems(self) -> list[str]:
        """Açılışı durduran sır sorunları (kasa). agent / runs belirteçleri yalnızca web araması (WA) ya da koşu
        ayrıntısı (KAY) açıkken zorunlu: kapalı kurulumda tanımsız belirteç hiçbir çağrıyı geçirmez. Tanımlıysa iki
        ayrı değer olmalı (SG F1.4)."""
        required = {"GUARD_GATEWAY_SECRET": self.guard_gateway_secret, "GUARD_TOKEN_PORTAL": self.guard_token_portal,
                    "GUARD_TOKEN_OPS": self.guard_token_ops}
        if self.web_search_enabled or self.run_detail_enabled:
            required |= {"GUARD_TOKEN_AGENT": self.guard_token_agent, "GUARD_TOKEN_RUNS": self.guard_token_runs}
        problems = [f"{name} tanımlı değil" for name, value in required.items() if not value]
        if self.guard_token_agent and self.guard_token_agent == self.guard_token_runs:
            problems.append("GUARD_TOKEN_AGENT ile GUARD_TOKEN_RUNS aynı")
        return problems


@lru_cache
def get_guard_settings() -> GuardSettings:
    return GuardSettings()
