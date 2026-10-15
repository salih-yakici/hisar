"""sandbox-service ayarları (ADR-042): yalnızca kendi alanları. DB yok, model anahtarı yok, Docker soketi yok —
Docker'a yalnızca süzgeçli vekilden (sandbox-docker-api) gidilir."""
from functools import lru_cache

from hisar_core.config import CoreSettings


class SandboxSettings(CoreSettings):
    # M1: docker (bugünkü yol, adım 6'ya kadar varsayılan) | agent-sandbox (kümede, servis hesabıyla)
    sandbox_backend: str = "docker"
    sandboxd_image: str = "hisar-sandboxd:v1.0.6"
    sandbox_runtime_class: str | None = None   # agent-sandbox: gvisor (sunucu); boş = runc (yalnızca yerel)
    sandbox_warm_pool: int = 1                 # agent-sandbox: kurum başına hazır bekleyen sandbox
    docker_api_url: str = "http://sandbox-docker-api:2375"
    sandbox_image: str = "hisar-sandbox:2"
    # Yalnızca yerel geliştirme (macOS'ta gVisor yok): runc + aynı kısıtlar; sunucuda boş (make check-env)
    sandbox_dev_runc: bool = False
    sandbox_service_token: str | None = None
    # Platform tavanları: kiracı kısıtı (limits.toml) bunları aşamaz; vekil de aynı tavanları zorlar
    max_memory_mb: int = 2048
    max_cpu_millis: int = 2000
    max_pids: int = 256
    max_disk_mb: int = 1024
    max_exec_timeout_s: int = 300
    max_session_ttl_s: int = 1800
    max_output_bytes: int = 64_000          # komut başına stdout+stderr (modele ve kullanıcıya kısaltılmış gider)
    max_file_bytes: int = 25 * 1024 * 1024  # tek dosya okuma / yazma
    # Ağ çıkışı (ADR-053): üçü de tanımlıysa izin listesi olan oturum bu ağa bağlanır ve yalnızca vekilden çıkar.
    # Biri eksikse ağ hiç açılmaz (oturum ağsız kalır).
    sandbox_network: str | None = None       # Docker ağı (internal; compose: sandboxnet)
    sandbox_egress_addr: str | None = None   # vekilin bu ağdaki sabit adresi (IP:port — konteynerde DNS yok)
    sandbox_egress_secret: str | None = None

    @property
    def egress_enabled(self) -> bool:
        return bool(self.sandbox_network and self.sandbox_egress_addr and self.sandbox_egress_secret)


@lru_cache
def get_sandbox_settings() -> SandboxSettings:
    return SandboxSettings()
