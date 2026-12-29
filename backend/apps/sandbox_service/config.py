"""sandbox-service ayarları (ADR-042, M1): yalnızca kendi alanları. DB yok, model anahtarı yok; Kubernetes API'ye
kümenin servis hesabıyla (infra/sandbox/k8s/hisar-base.yaml)."""
from functools import lru_cache

from hisar_core.config import CoreSettings


class SandboxSettings(CoreSettings):
    sandbox_image: str = "hisar-sandbox:3"
    sandboxd_image: str = "hisar-sandboxd:v1.0.6"
    sandbox_runtime_class: str | None = None   # gvisor (sunucu); boş = runc (yalnızca yerel geliştirme)
    sandbox_browser_image: str | None = None   # tarayıcı (TA, ADR-078); boş = tarayıcılı oturum yok
    sandbox_warm_pool: int = 1                 # kurum başına hazır bekleyen sandbox
    sandbox_token_agent: str | None = None     # agent-service → sandbox-service (SG F1.4: çift başına)
    sandbox_token_runs: str | None = None      # runs-worker → sandbox-service
    # İş belirtecinin açık anahtarları (SG F2 K3; JWKS, sır değil): agent-service ve runs-worker kasa anahtarları
    sandbox_job_jwks: str | None = None
    # Platform tavanları: kiracı kısıtı (limits.toml) bunları aşamaz
    max_memory_mb: int = 2048
    max_cpu_millis: int = 2000
    max_pids: int = 256
    max_disk_mb: int = 1024
    max_exec_timeout_s: int = 300
    max_session_ttl_s: int = 1800
    max_code_life_s: int = 3000             # yenilenen kod oturumunun toplam ömrü: en uzun koşuyu (2.910 sn) kapsar
    max_open_sessions: int = 72             # bütün kurumların açık oturumu (düğüm 110 pod); bir kurum en çok yarısı
    max_output_bytes: int = 64_000          # komut başına stdout+stderr (modele ve kullanıcıya kısaltılmış gider)
    max_file_bytes: int = 25 * 1024 * 1024  # tek dosya okuma / yazma
    # Ağ çıkışı (ADR-053): ikisi de tanımlıysa izin listesi olan oturum kümedeki vekilden çıkar; biri eksikse ağ
    # hiç açılmaz (oturum ağsız kalır)
    sandbox_egress_addr: str | None = None   # vekilin sabit küme IP'si:port (sandbox'ta DNS yok)
    sandbox_egress_secret: str | None = None


    def service_tokens(self) -> dict[str, str | None]:
        return {"agent-service": self.sandbox_token_agent, "runs-worker": self.sandbox_token_runs}


@lru_cache
def get_sandbox_settings() -> SandboxSettings:
    return SandboxSettings()
