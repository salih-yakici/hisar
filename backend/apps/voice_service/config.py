"""voice-service ayarları: yalnızca kendi alanları (security Z4). Master key, Keycloak sırları YOK."""
from functools import lru_cache
from pathlib import Path

from hisar_core.config import INFRA_DIR, CoreSettings


class VoiceSettings(CoreSettings):
    voice_catalog_dir: Path = INFRA_DIR.parent / "catalog" / "voices"    # ADR-088: ses kataloğu
    # KVKK desen paketi (ADR-100, GS): görüşme sonucunun metin alanlarını maskeler; yalnızca voice-worker yükler
    guardrail_pack_file: Path = INFRA_DIR.parent / "catalog" / "guardrails" / "kvkk.yaml"
    # Kurum seslerinin örnekleri (SES S4a): yalnızca okuma; sır yoksa kurum sesi seslendirilemez
    objectstore_endpoint: str = "localhost:9000"
    objectstore_secure: bool = False
    voice_files_user: str = "voice-service"
    voice_files_secret: str | None = None
    voice_bucket: str = "voice"
    # Filigran servisi (SES S4b, AudioSeal): yoksa seslendirme watermark_unavailable (filigransız ses verilmez)
    watermark_url: str | None = None
    watermark_token: str | None = None      # servis belirteci (SG F0.4)
    vllm_api_key: str = ""                  # GPU'daki ses modeline doğrudan çağrı (akış, kurum sesi; SG F0.4)
    # Toplu iş (SES S5): kuyruktaki işin anahtarı bununla şifrelenir (voice-service, voice-worker, portal-api aynı sır)
    voice_batch_key_secret: str | None = None
    batch_analysis_timeout_s: float = 180.0


@lru_cache
def get_voice_settings() -> VoiceSettings:
    return VoiceSettings()
