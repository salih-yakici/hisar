"""sandbox-service ayarları (ADR-042): yalnızca kendi alanları. DB yok, model anahtarı yok, Docker soketi yok —
Docker'a yalnızca süzgeçli vekilden (sandbox-docker-api) gidilir."""
from functools import lru_cache

from hisar_core.config import CoreSettings


class SandboxSettings(CoreSettings):
    docker_api_url: str = "http://sandbox-docker-api:2375"
    sandbox_image: str = "hisar-sandbox:1"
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


@lru_cache
def get_sandbox_settings() -> SandboxSettings:
    return SandboxSettings()
