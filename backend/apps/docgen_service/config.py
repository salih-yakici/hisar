"""docgen-service ayarları (SM, ADR-108): yalnızca kendi alanları. Model anahtarı, LiteLLM ve Keycloak sırrı YOK; çıkış
ağı yok. Nesne deposu kullanıcısı `docgen` (politika yalnızca `docgen/` öneki), veritabanı kullanıcısı
`hisar_svc_docgen-service` (docgen + platform kısıt okuması; adım 8)."""
from functools import lru_cache

from hisar_core.config import CoreSettings


class DocgenSettings(CoreSettings):
    # Servisler arası belirteçler, çağıran başına (SG F1.4): portal-api şablon işleme / silme, agent-service ve
    # runs-worker çizim. Ayrı değerler: sızan çift yenilenir, kim çağırdığı bilinir (security koşul 5)
    docgen_token_portal: str | None = None
    docgen_token_agent: str | None = None
    docgen_token_runs: str | None = None
    # Döndürmede önceki değer bir süre geçerli (SG F2 P2, guard-service emsali): çağrılar kesilmez
    docgen_token_portal_previous: str | None = None
    docgen_token_agent_previous: str | None = None
    docgen_token_runs_previous: str | None = None
    # İş belirtecinin açık anahtarları (JWKS, sır değil): kasa kuruluysa kasadan (`docgen-portal`, `docgen-agent`,
    # `docgen-runs`); bu alan yalnızca yerel / test yedeği
    docgen_job_jwks: str | None = None
    objectstore_endpoint: str = "localhost:9000"
    objectstore_secure: bool = False
    docgen_store_user: str = "docgen"
    docgen_store_secret: str | None = None
    docgen_bucket: str = "docgen"
    # Süreç tavanları (kurum kısıtları bunların altında): eş zamanlı python-pptx / Pillow işi ve istek gövdesi
    docgen_max_concurrency: int = 2
    docgen_max_body_bytes: int = 32 * 1024 * 1024

    def service_tokens(self) -> dict[str, tuple[str | None, ...]]:
        """Çağıran → (yeni, önceki) belirteç; ikisi de geçer (`hisar_core.service_token.match_service_token`)."""
        return {"portal-api": (self.docgen_token_portal, self.docgen_token_portal_previous),
                "agent-service": (self.docgen_token_agent, self.docgen_token_agent_previous),
                "runs-worker": (self.docgen_token_runs, self.docgen_token_runs_previous)}

    def token_problems(self) -> list[str]:
        """Açılışı durduran sır sorunları (kasa): üç belirteç tanımlı ve birbirinden farklı olmalı."""
        named = {"DOCGEN_TOKEN_PORTAL": self.docgen_token_portal, "DOCGEN_TOKEN_AGENT": self.docgen_token_agent,
                 "DOCGEN_TOKEN_RUNS": self.docgen_token_runs}
        problems = [f"{name} tanımlı değil" for name, value in named.items() if not value]
        values = [v for v in named.values() if v]
        if len(set(values)) != len(values):
            problems.append("docgen-service servis belirteçleri birbirinden farklı olmalı")
        return problems


@lru_cache
def get_docgen_settings() -> DocgenSettings:
    return DocgenSettings()
