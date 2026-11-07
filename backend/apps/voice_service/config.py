"""voice-service ayarları: yalnızca kendi alanları (security Z4). Master key, Keycloak sırları YOK."""
from functools import lru_cache
from pathlib import Path

from hisar_core.config import INFRA_DIR, CoreSettings


class VoiceSettings(CoreSettings):
    voice_catalog_dir: Path = INFRA_DIR.parent / "catalog" / "voices"    # ADR-088: ses kataloğu
    # Ses modeli çağrısının süresi (sn): 25 MB'lık kaydın transkripsiyonu ya da 4000 karakterin seslendirmesi
    speech_timeout_s: float = 120.0


@lru_cache
def get_voice_settings() -> VoiceSettings:
    return VoiceSettings()
